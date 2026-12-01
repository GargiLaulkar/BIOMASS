from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database.db import get_db
from database.models import Farm
from backend.app.schemas.schemas import FarmerMatchingResult
from backend.app.matching.engine import run_matching_engine
from backend.app.auth_utils import get_current_user

router = APIRouter(prefix="/api/matching", tags=["Matching Engine"])

@router.get("/{farm_id}", response_model=FarmerMatchingResult)
def get_farm_matches(farm_id: int, db: Session = Depends(get_db), current_user = Depends(get_current_user)):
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

    result = run_matching_engine(farm_id=farm_id, db=db)
    if "error" in result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=result["error"]
        )
    return result
