from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
from pydantic import BaseModel

from database.db import get_db
from database.models import Farm, Buyer, User, ProcurementApplication, BuyerDemand
from backend.app.schemas.schemas import (
    BuyerResponse,
    FarmCropResponse,
    BiomassPredictionResponse,
    NearbyFarmSummary,
)
from backend.app.auth_utils import get_current_user, get_current_buyer
from backend.app.api.buyers import serialize_buyer_for_user

router = APIRouter(prefix="/api/gis", tags=["GIS"])

class NearbyBuyerResponse(BaseModel):
    buyer: BuyerResponse
    distance_km: float

    class Config:
        from_attributes = True

class NearbyFarmResponse(BaseModel):
    farm: NearbyFarmSummary
    distance_km: float
    farmer_name: Optional[str] = None
    farmer_contact: Optional[str] = None
    location_approximate: bool = True

    class Config:
        from_attributes = True

@router.get("/nearby-buyers", response_model=List[NearbyBuyerResponse])
def get_nearby_buyers(
    farm_id: int = Query(...),
    radius_km: float = Query(50.0, ge=1.0, le=100.0), # limited to 1-100km
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Fetch farm coordinates
    farm = db.query(Farm).filter(Farm.id == farm_id).first()
    if not farm:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with id {farm_id} not found"
        )
    if farm.farmer_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You do not own this farm."
        )
    
    # Query buyers and compute distance using sqlite registered haversine function
    distance_expr = func.haversine(farm.latitude, farm.longitude, Buyer.latitude, Buyer.longitude)
    
    nearby_query = db.query(Buyer, distance_expr.label("distance")) \
                     .filter(distance_expr <= radius_km) \
                     .order_by("distance") \
                     .all()
    
    results = []
    for buyer, dist in nearby_query:
        results.append(NearbyBuyerResponse(
            buyer=serialize_buyer_for_user(buyer, current_user),
            distance_km=round(float(dist), 2)
        ))
        
    return results

@router.get("/nearby-farms", response_model=List[NearbyFarmResponse])
def get_nearby_farms(
    buyer_id: Optional[int] = Query(None),
    radius_km: float = Query(50.0, ge=1.0, le=100.0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_buyer)
):
    if buyer_id is not None:
        buyer = db.query(Buyer).filter(Buyer.id == buyer_id).first()
        if not buyer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Buyer with id {buyer_id} not found"
            )
        if buyer.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: You can only query nearby farms from your own buyer profile"
            )
    else:
        buyer = db.query(Buyer).filter(Buyer.user_id == current_user.id).first()
        if not buyer:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You must create a buyer profile before querying nearby farms"
            )

    distance_expr = func.haversine(buyer.latitude, buyer.longitude, Farm.latitude, Farm.longitude)
    nearby_query = db.query(Farm, distance_expr.label("distance")) \
                     .filter(distance_expr <= radius_km) \
                     .order_by("distance") \
                     .all()

    accepted_apps = (
        db.query(ProcurementApplication)
        .join(BuyerDemand, ProcurementApplication.demand_id == BuyerDemand.id)
        .filter(
            BuyerDemand.buyer_id == buyer.id,
            ProcurementApplication.status == "accepted",
        )
        .order_by(ProcurementApplication.id.desc())
        .all()
    )
    accepted_by_farm_id = {}
    for app_row in accepted_apps:
        if app_row.farm_id not in accepted_by_farm_id:
            accepted_by_farm_id[app_row.farm_id] = app_row

    results = []
    for farm, dist in nearby_query:
        accepted_app = accepted_by_farm_id.get(farm.id)
        crops = [FarmCropResponse.model_validate(fc) for fc in farm.farm_crops]
        preds = [BiomassPredictionResponse.model_validate(bp) for bp in farm.biomass_predictions]
        if accepted_app is not None:
            owner = farm.farmer
            contact = (
                accepted_app.farmer_contact.strip()
                if accepted_app.farmer_contact and accepted_app.farmer_contact.strip()
                else None
            )
            farm_summary = NearbyFarmSummary(
                id=farm.id,
                farmer_id=farm.farmer_id,
                farm_name=farm.farm_name,
                latitude=farm.latitude,
                longitude=farm.longitude,
                location_approximate=False,
                district=farm.district,
                state=farm.state,
                farm_crops=crops,
                biomass_predictions=preds,
            )
            results.append(NearbyFarmResponse(
                farm=farm_summary,
                distance_km=round(float(dist), 2),
                farmer_name=owner.name if owner else None,
                farmer_contact=contact,
                location_approximate=False,
            ))
        else:
            farm_summary = NearbyFarmSummary(
                id=farm.id,
                farmer_id=None,
                farm_name=farm.farm_name,
                latitude=round(float(farm.latitude), 2),
                longitude=round(float(farm.longitude), 2),
                location_approximate=True,
                district=farm.district,
                state=farm.state,
                farm_crops=crops,
                biomass_predictions=preds,
            )
            results.append(NearbyFarmResponse(
                farm=farm_summary,
                distance_km=round(float(dist), 2),
                farmer_name=None,
                farmer_contact=None,
                location_approximate=True,
            ))

    return results

