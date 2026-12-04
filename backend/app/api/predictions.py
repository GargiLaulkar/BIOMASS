from fastapi import APIRouter, Depends, HTTPException, status
import json
from sqlalchemy.orm import Session
from typing import Optional

from database.db import get_db
from database.models import BiomassPrediction, YieldPrediction, FarmCrop, Crop, Farm
from backend.app.schemas.schemas import BiomassPredictionRequest, BiomassPredictionResponse, FarmPredictionDetail
from backend.app.services.biomass import calculate_biomass_prediction
from backend.app.auth_utils import get_current_user

router = APIRouter(prefix="/api/predictions", tags=["Predictions"])

@router.post("/biomass", response_model=BiomassPredictionResponse)
def predict_biomass(request: BiomassPredictionRequest, db: Session = Depends(get_db), current_user = Depends(get_current_user)):
    farm = db.query(Farm).filter(Farm.id == request.farm_id).first()
    if not farm:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with id {request.farm_id} not found"
        )
    if farm.farmer_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You do not own this farm."
        )

    result = calculate_biomass_prediction(
        farm_id=request.farm_id,
        crop_id=request.crop_id,
        cultivated_area=request.cultivated_area,
        harvest_date=request.expected_harvest_date,
        db=db
    )
    if "error" in result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result["error"]
        )
    return {
        "id": result["biomass_prediction"].id,
        "farm_id": result["biomass_prediction"].farm_id,
        "biomass_quantity": result["biomass_prediction"].biomass_quantity,
        "availability_start": result["biomass_prediction"].availability_start,
        "availability_end": result["biomass_prediction"].availability_end,
        "confidence": result["biomass_prediction"].confidence,
        "model_version": result["biomass_prediction"].model_version,
        "inputs_used": result["inputs_used"],
        "uncertainty": result["uncertainty"],
    }

@router.get("/{farm_id}", response_model=FarmPredictionDetail)
def get_latest_prediction(farm_id: int, db: Session = Depends(get_db), current_user = Depends(get_current_user)):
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

    # Fetch latest yield and biomass predictions
    biomass = db.query(BiomassPrediction) \
                .filter(BiomassPrediction.farm_id == farm_id) \
                .order_by(BiomassPrediction.id.desc()) \
                .first()
                
    yield_pred = db.query(YieldPrediction) \
                   .filter(YieldPrediction.farm_id == farm_id) \
                   .order_by(YieldPrediction.id.desc()) \
                   .first()

    # Look up the crop coefficients from the farm's first crop entry
    residue_ratio = None
    recovery_factor = None
    cultivated_area = None
    farm_crop = db.query(FarmCrop).filter(FarmCrop.farm_id == farm_id).first()
    if farm_crop:
        cultivated_area = farm_crop.cultivated_area
        crop = db.query(Crop).filter(Crop.id == farm_crop.crop_id).first()
        if crop:
            residue_ratio = crop.residue_ratio
            recovery_factor = crop.recovery_factor

    if biomass is not None and getattr(biomass, "inputs_used_json", None):
        try:
            biomass.inputs_used = json.loads(biomass.inputs_used_json)
        except (json.JSONDecodeError, TypeError):
            biomass.inputs_used = None
    if biomass is not None and getattr(biomass, "uncertainty_json", None):
        try:
            biomass.uncertainty = json.loads(biomass.uncertainty_json)
        except (json.JSONDecodeError, TypeError):
            biomass.uncertainty = None

    return FarmPredictionDetail(
        yield_prediction=yield_pred.predicted_yield if yield_pred else None,
        biomass_prediction=biomass,
        residue_ratio=residue_ratio,
        recovery_factor=recovery_factor,
        cultivated_area=cultivated_area
    )

