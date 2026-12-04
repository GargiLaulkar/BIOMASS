from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
from pydantic import BaseModel

from database.db import get_db
from database.models import Farm, Buyer, User
from backend.app.schemas.schemas import BuyerResponse, FarmResponse
from backend.app.auth_utils import get_current_user, get_current_buyer
from backend.app.api.buyers import serialize_buyer_for_user

router = APIRouter(prefix="/api/gis", tags=["GIS"])

class NearbyBuyerResponse(BaseModel):
    buyer: BuyerResponse
    distance_km: float

    class Config:
        from_attributes = True

class NearbyFarmResponse(BaseModel):
    farm: FarmResponse
    distance_km: float
    farmer_name: Optional[str] = None
    farmer_contact: Optional[str] = None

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

    results = []
    for farm, dist in nearby_query:
        owner = farm.farmer
        results.append(NearbyFarmResponse(
            farm=FarmResponse.model_validate(farm),
            distance_km=round(float(dist), 2),
            farmer_name=owner.name if owner else None,
            farmer_contact=(owner.phone if owner and owner.phone else None),
        ))

    return results

