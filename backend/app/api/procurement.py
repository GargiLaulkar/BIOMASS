from datetime import datetime
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database.db import get_db
from database.models import (
    Buyer,
    BuyerDemand,
    Farm,
    ProcurementApplication,
    ProcurementSlot,
    User,
)
from backend.app.auth_utils import get_current_buyer, get_current_farmer, get_current_user
from backend.app.schemas.schemas import (
    ProcurementApplicationCreate,
    ProcurementApplicationResponse,
    ProcurementSlotBook,
    ProcurementSlotCreate,
    ProcurementSlotResponse,
)

router = APIRouter(prefix="/api/procurement", tags=["Procurement"])


def _farm_crop_names(farm: Farm | None) -> str | None:
    if not farm or not farm.farm_crops:
        return None
    names = [
        fc.crop.crop_name
        for fc in farm.farm_crops
        if fc.crop is not None and fc.crop.crop_name
    ]
    return ", ".join(names) if names else None


def _serialize_application(app: ProcurementApplication) -> ProcurementApplicationResponse:
    demand = app.demand
    buyer = demand.buyer if demand else None
    farm = app.farm
    farmer = app.farmer
    contact = app.farmer_contact or (farmer.phone if farmer and farmer.phone else None)
    return ProcurementApplicationResponse(
        id=app.id,
        demand_id=app.demand_id,
        farm_id=app.farm_id,
        farmer_id=app.farmer_id,
        offered_quantity=app.offered_quantity,
        farmer_contact=contact,
        notes=app.notes,
        status=app.status,
        created_at=app.created_at,
        updated_at=app.updated_at,
        company_name=buyer.company_name if buyer else None,
        buyer_id=buyer.id if buyer else None,
        biomass_type=demand.biomass_type if demand else None,
        offered_price=demand.offered_price if demand else None,
        required_quantity=demand.required_quantity if demand else None,
        farmer_name=farmer.name if farmer else None,
        farm_name=farm.farm_name if farm else None,
        district=farm.district if farm else None,
        state=farm.state if farm else None,
        crop_name=_farm_crop_names(farm),
    )


def _serialize_slot(slot: ProcurementSlot) -> ProcurementSlotResponse:
    buyer = slot.buyer
    demand = slot.demand
    farm = slot.farm
    farmer = farm.farmer if farm else (slot.booked_by if slot.booked_by_role == "farmer" else None)
    farmer_contact = None
    if slot.application and slot.application.farmer_contact:
        farmer_contact = slot.application.farmer_contact
    elif farmer and farmer.phone:
        farmer_contact = farmer.phone
    return ProcurementSlotResponse(
        id=slot.id,
        buyer_id=slot.buyer_id,
        demand_id=slot.demand_id,
        application_id=slot.application_id,
        farm_id=slot.farm_id,
        booked_by_user_id=slot.booked_by_user_id,
        booked_by_role=slot.booked_by_role,
        slot_date=slot.slot_date,
        time_window=slot.time_window,
        quantity_tonnes=slot.quantity_tonnes,
        location_note=slot.location_note,
        status=slot.status,
        created_at=slot.created_at,
        company_name=buyer.company_name if buyer else None,
        biomass_type=demand.biomass_type if demand else None,
        farmer_name=farmer.name if farmer else None,
        farmer_contact=farmer_contact,
        farm_name=farm.farm_name if farm else None,
        farm_district=farm.district if farm else None,
        farm_state=farm.state if farm else None,
        crop_name=_farm_crop_names(farm),
    )


@router.post("/apply", response_model=ProcurementApplicationResponse, status_code=status.HTTP_201_CREATED)
def apply_for_request(
    payload: ProcurementApplicationCreate,
    current_user: User = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    demand = db.query(BuyerDemand).filter(BuyerDemand.id == payload.demand_id).first()
    if not demand:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Procurement request not found")

    farm = db.query(Farm).filter(Farm.id == payload.farm_id).first()
    if not farm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farm not found")
    if farm.farmer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: You do not own this farm")

    contact = payload.farmer_contact.strip() if payload.farmer_contact else (current_user.phone or None)
    app_row = ProcurementApplication(
        demand_id=demand.id,
        farm_id=farm.id,
        farmer_id=current_user.id,
        offered_quantity=payload.offered_quantity,
        farmer_contact=contact,
        notes=payload.notes.strip() if payload.notes else None,
        status="pending",
    )
    db.add(app_row)
    db.commit()
    db.refresh(app_row)
    return _serialize_application(app_row)


@router.get("/applications/me", response_model=List[ProcurementApplicationResponse])
def get_my_applications(
    current_user: User = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ProcurementApplication)
        .filter(ProcurementApplication.farmer_id == current_user.id)
        .order_by(ProcurementApplication.id.desc())
        .all()
    )
    return [_serialize_application(r) for r in rows]


@router.get("/requests/incoming", response_model=List[ProcurementApplicationResponse])
def get_incoming_applications(
    current_user: User = Depends(get_current_buyer),
    db: Session = Depends(get_db),
):
    buyer = db.query(Buyer).filter(Buyer.user_id == current_user.id).first()
    if not buyer:
        return []
    rows = (
        db.query(ProcurementApplication)
        .join(BuyerDemand, ProcurementApplication.demand_id == BuyerDemand.id)
        .filter(BuyerDemand.buyer_id == buyer.id)
        .order_by(ProcurementApplication.id.desc())
        .all()
    )
    return [_serialize_application(r) for r in rows]


@router.post("/applications/{app_id}/accept", response_model=ProcurementApplicationResponse)
def accept_application(
    app_id: int,
    current_user: User = Depends(get_current_buyer),
    db: Session = Depends(get_db),
):
    app_row = db.query(ProcurementApplication).filter(ProcurementApplication.id == app_id).first()
    if not app_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    if not app_row.demand or not app_row.demand.buyer or app_row.demand.buyer.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: Not authorized for this request")

    app_row.status = "accepted"
    app_row.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(app_row)
    return _serialize_application(app_row)


@router.post("/applications/{app_id}/reject", response_model=ProcurementApplicationResponse)
def reject_application(
    app_id: int,
    current_user: User = Depends(get_current_buyer),
    db: Session = Depends(get_db),
):
    app_row = db.query(ProcurementApplication).filter(ProcurementApplication.id == app_id).first()
    if not app_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    if not app_row.demand or not app_row.demand.buyer or app_row.demand.buyer.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: Not authorized for this request")

    app_row.status = "rejected"
    app_row.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(app_row)
    return _serialize_application(app_row)


@router.get("/slots", response_model=List[ProcurementSlotResponse])
def list_procurement_slots(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == "buyer":
        buyer = db.query(Buyer).filter(Buyer.user_id == current_user.id).first()
        if not buyer:
            return []
        rows = (
            db.query(ProcurementSlot)
            .filter(ProcurementSlot.buyer_id == buyer.id)
            .order_by(ProcurementSlot.slot_date.asc(), ProcurementSlot.id.desc())
            .all()
        )
        return [_serialize_slot(r) for r in rows]

    # Farmers see open buyer-created available slots plus their own booked/confirmed slots
    my_farm_ids = [
        f.id for f in db.query(Farm.id).filter(Farm.farmer_id == current_user.id).all()
    ]
    all_rows = (
        db.query(ProcurementSlot)
        .order_by(ProcurementSlot.slot_date.asc(), ProcurementSlot.id.desc())
        .all()
    )
    visible = [
        r
        for r in all_rows
        if r.status == "available"
        or r.booked_by_user_id == current_user.id
        or (r.farm_id is not None and r.farm_id in my_farm_ids)
    ]
    return [_serialize_slot(r) for r in visible]


@router.post("/slots", response_model=ProcurementSlotResponse, status_code=status.HTTP_201_CREATED)
def create_or_book_slot(
    payload: ProcurementSlotCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == "buyer":
        buyer = db.query(Buyer).filter(Buyer.user_id == current_user.id).first()
        if not buyer:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Create a facility profile before scheduling procurement slots",
            )
        demand_id = payload.demand_id
        if demand_id is not None:
            demand = db.query(BuyerDemand).filter(
                BuyerDemand.id == demand_id,
                BuyerDemand.buyer_id == buyer.id,
            ).first()
            if not demand:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Demand not found for your facility")

        farm_id = payload.farm_id
        if farm_id is not None:
            farm = db.query(Farm).filter(Farm.id == farm_id).first()
            if not farm:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farm not found")

        slot_status = "booked" if farm_id is not None else "available"
        slot = ProcurementSlot(
            buyer_id=buyer.id,
            demand_id=demand_id,
            application_id=payload.application_id,
            farm_id=farm_id,
            booked_by_user_id=current_user.id,
            booked_by_role="buyer",
            slot_date=payload.slot_date,
            time_window=payload.time_window.strip(),
            quantity_tonnes=payload.quantity_tonnes,
            location_note=payload.location_note.strip() if payload.location_note else None,
            status=slot_status,
        )
        db.add(slot)
        db.commit()
        db.refresh(slot)
        return _serialize_slot(slot)

    # Farmer booking a procurement slot
    if payload.farm_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="farm_id is required to book a slot")
    farm = db.query(Farm).filter(Farm.id == payload.farm_id).first()
    if not farm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farm not found")
    if farm.farmer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: You do not own this farm")

    buyer_id = payload.buyer_id
    demand_id = payload.demand_id
    if demand_id is not None:
        demand = db.query(BuyerDemand).filter(BuyerDemand.id == demand_id).first()
        if not demand:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Procurement request not found")
        buyer_id = buyer_id or demand.buyer_id
    if buyer_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="buyer_id or demand_id is required")
    buyer = db.query(Buyer).filter(Buyer.id == buyer_id).first()
    if not buyer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Buyer facility not found")

    slot = ProcurementSlot(
        buyer_id=buyer.id,
        demand_id=demand_id,
        application_id=payload.application_id,
        farm_id=farm.id,
        booked_by_user_id=current_user.id,
        booked_by_role="farmer",
        slot_date=payload.slot_date,
        time_window=payload.time_window.strip(),
        quantity_tonnes=payload.quantity_tonnes,
        location_note=payload.location_note.strip() if payload.location_note else None,
        status="booked",
    )
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return _serialize_slot(slot)


@router.post("/slots/{slot_id}/book", response_model=ProcurementSlotResponse)
def book_available_slot(
    slot_id: int,
    payload: ProcurementSlotBook,
    current_user: User = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    slot = db.query(ProcurementSlot).filter(ProcurementSlot.id == slot_id).first()
    if not slot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Slot not found")
    if slot.status != "available":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Slot is no longer available")

    farm = db.query(Farm).filter(Farm.id == payload.farm_id).first()
    if not farm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farm not found")
    if farm.farmer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: You do not own this farm")

    slot.farm_id = farm.id
    slot.booked_by_user_id = current_user.id
    slot.booked_by_role = "farmer"
    slot.status = "booked"
    db.commit()
    db.refresh(slot)
    return _serialize_slot(slot)


@router.post("/slots/{slot_id}/confirm", response_model=ProcurementSlotResponse)
def confirm_slot(
    slot_id: int,
    current_user: User = Depends(get_current_buyer),
    db: Session = Depends(get_db),
):
    slot = db.query(ProcurementSlot).filter(ProcurementSlot.id == slot_id).first()
    if not slot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Slot not found")
    if not slot.buyer or slot.buyer.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: Not authorized for this slot")

    slot.status = "confirmed"
    db.commit()
    db.refresh(slot)
    return _serialize_slot(slot)
