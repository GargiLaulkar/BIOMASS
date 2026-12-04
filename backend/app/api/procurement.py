from __future__ import annotations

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


def _clean_contact(raw: str | None) -> str | None:
    if raw is None:
        return None
    stripped = raw.strip()
    return stripped if stripped else None


def _serialize_application(app: ProcurementApplication, current_user: User) -> ProcurementApplicationResponse:
    demand = app.demand
    buyer = demand.buyer if demand else None
    farm = app.farm
    farmer = app.farmer
    is_farmer_owner = app.farmer_id == current_user.id
    is_buyer_owner = bool(buyer is not None and buyer.user_id == current_user.id)
    raw_contact = _clean_contact(app.farmer_contact)
    if is_farmer_owner or (is_buyer_owner and app.status == "accepted"):
        contact = raw_contact
    else:
        contact = None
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


def _get_accepted_application_for_slot(slot: ProcurementSlot, db: Session) -> ProcurementApplication | None:
    if slot.application is not None:
        return slot.application if slot.application.status == "accepted" else None
    if slot.farm_id is None:
        return None
    q = (
        db.query(ProcurementApplication)
        .join(BuyerDemand, ProcurementApplication.demand_id == BuyerDemand.id)
        .filter(
            ProcurementApplication.farm_id == slot.farm_id,
            BuyerDemand.buyer_id == slot.buyer_id,
            ProcurementApplication.status == "accepted",
        )
    )
    if slot.demand_id is not None:
        q = q.filter(ProcurementApplication.demand_id == slot.demand_id)
    return q.order_by(ProcurementApplication.id.desc()).first()


def _serialize_slot(slot: ProcurementSlot, current_user: User, db: Session) -> ProcurementSlotResponse:
    buyer = slot.buyer
    demand = slot.demand
    is_farmer_owner = (
        slot.booked_by_user_id == current_user.id
        or (slot.farm is not None and slot.farm.farmer_id == current_user.id)
        or (slot.application is not None and slot.application.farmer_id == current_user.id)
    )
    is_buyer_owner = bool(buyer is not None and buyer.user_id == current_user.id)

    farmer_name = None
    farmer_contact = None
    farm_id = None
    application_id = None
    farm_name = None
    farm_district = None
    farm_state = None
    crop_name = None

    if current_user.role == "farmer" and is_farmer_owner:
        farm = slot.farm
        farmer = farm.farmer if farm else current_user
        farmer_name = farmer.name if farmer else None
        farmer_contact = _clean_contact(slot.application.farmer_contact) if slot.application else None
        farm_id = slot.farm_id
        application_id = slot.application_id
        farm_name = farm.farm_name if farm else None
        farm_district = farm.district if farm else None
        farm_state = farm.state if farm else None
        crop_name = _farm_crop_names(farm)
    elif current_user.role == "buyer" and is_buyer_owner:
        farm_id = slot.farm_id
        application_id = slot.application_id
        accepted_app = _get_accepted_application_for_slot(slot, db)
        if accepted_app is not None:
            farm = slot.farm or accepted_app.farm
            farmer = (farm.farmer if farm else None) or accepted_app.farmer
            farmer_name = farmer.name if farmer else None
            farmer_contact = _clean_contact(accepted_app.farmer_contact)
            farm_name = farm.farm_name if farm else None
            farm_district = farm.district if farm else None
            farm_state = farm.state if farm else None
            crop_name = _farm_crop_names(farm)

    return ProcurementSlotResponse(
        id=slot.id,
        buyer_id=slot.buyer_id,
        demand_id=slot.demand_id,
        application_id=application_id,
        farm_id=farm_id,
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
        farmer_name=farmer_name,
        farmer_contact=farmer_contact,
        farm_name=farm_name,
        farm_district=farm_district,
        farm_state=farm_state,
        crop_name=crop_name,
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

    contact = _clean_contact(payload.farmer_contact)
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
    return _serialize_application(app_row, current_user)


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
    return [_serialize_application(r, current_user) for r in rows]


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
    return [_serialize_application(r, current_user) for r in rows]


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
    if app_row.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot accept application with status '{app_row.status}'; only 'pending' applications can be accepted",
        )

    app_row.status = "accepted"
    app_row.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(app_row)
    return _serialize_application(app_row, current_user)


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
    if app_row.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot reject application with status '{app_row.status}'; only 'pending' applications can be rejected",
        )

    app_row.status = "rejected"
    app_row.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(app_row)
    return _serialize_application(app_row, current_user)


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
        return [_serialize_slot(r, current_user, db) for r in rows]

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
        if (r.status == "available" and r.farm_id is None and r.application_id is None)
        or r.booked_by_user_id == current_user.id
        or (r.farm_id is not None and r.farm_id in my_farm_ids)
        or (r.application is not None and r.application.farmer_id == current_user.id)
    ]
    return [_serialize_slot(r, current_user, db) for r in visible]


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
        if payload.buyer_id is not None and payload.buyer_id != buyer.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: buyer_id does not match your facility profile",
            )

        demand_id = payload.demand_id
        if demand_id is not None:
            demand = db.query(BuyerDemand).filter(BuyerDemand.id == demand_id).first()
            if not demand:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Demand not found")
            if demand.buyer_id != buyer.id:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: You do not own this demand")

        app_row = None
        farm_id = payload.farm_id
        if payload.application_id is not None:
            app_row = db.query(ProcurementApplication).filter(ProcurementApplication.id == payload.application_id).first()
            if not app_row:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
            if not app_row.demand or app_row.demand.buyer_id != buyer.id:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: Not authorized for this application")
            if app_row.status == "rejected":
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot create slot for a rejected application")
            if demand_id is not None and app_row.demand_id != demand_id:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="demand_id does not match the specified application")
            if farm_id is not None and app_row.farm_id != farm_id:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="farm_id does not match the specified application")
            demand_id = demand_id or app_row.demand_id
            farm_id = farm_id or app_row.farm_id

        if farm_id is not None:
            farm = db.query(Farm).filter(Farm.id == farm_id).first()
            if not farm:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farm not found")
            if app_row is None:
                app_q = (
                    db.query(ProcurementApplication)
                    .join(BuyerDemand, ProcurementApplication.demand_id == BuyerDemand.id)
                    .filter(
                        ProcurementApplication.farm_id == farm.id,
                        BuyerDemand.buyer_id == buyer.id,
                    )
                )
                if demand_id is not None:
                    app_q = app_q.filter(ProcurementApplication.demand_id == demand_id)
                apps = app_q.order_by(ProcurementApplication.id.desc()).all()
                active_apps = [a for a in apps if a.status in ("accepted", "pending")]
                if not active_apps:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Forbidden: Farm has not applied to your demand",
                    )
                accepted_apps = [a for a in active_apps if a.status == "accepted"]
                app_row = accepted_apps[0] if accepted_apps else active_apps[0]
                if demand_id is None:
                    demand_id = app_row.demand_id

        slot_status = "booked" if farm_id is not None else "available"
        slot = ProcurementSlot(
            buyer_id=buyer.id,
            demand_id=demand_id,
            application_id=app_row.id if app_row is not None else None,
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
        return _serialize_slot(slot, current_user, db)

    # Farmer booking a procurement slot (allowed without an application; farm ownership required)
    if payload.farm_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="farm_id is required to book a slot")
    farm = db.query(Farm).filter(Farm.id == payload.farm_id).first()
    if not farm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farm not found")
    if farm.farmer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: You do not own this farm")

    app_row = None
    if payload.application_id is not None:
        app_row = db.query(ProcurementApplication).filter(ProcurementApplication.id == payload.application_id).first()
        if not app_row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
        if app_row.farmer_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: Not authorized for this application")
        if app_row.farm_id != farm.id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="farm_id does not match the specified application")
        if app_row.status == "rejected":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot book slot for a rejected application")
        if payload.demand_id is not None and payload.demand_id != app_row.demand_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="demand_id does not match the specified application")
        if payload.buyer_id is not None and app_row.demand and payload.buyer_id != app_row.demand.buyer_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="buyer_id does not match the specified application")

    buyer_id = payload.buyer_id
    demand_id = payload.demand_id or (app_row.demand_id if app_row is not None else None)
    if demand_id is not None:
        demand = db.query(BuyerDemand).filter(BuyerDemand.id == demand_id).first()
        if not demand:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Procurement request not found")
        if buyer_id is not None and buyer_id != demand.buyer_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="buyer_id does not match the demand's buyer")
        buyer_id = demand.buyer_id
    if buyer_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="buyer_id or demand_id is required")
    buyer = db.query(Buyer).filter(Buyer.id == buyer_id).first()
    if not buyer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Buyer facility not found")

    slot = ProcurementSlot(
        buyer_id=buyer.id,
        demand_id=demand_id,
        application_id=app_row.id if app_row is not None else None,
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
    return _serialize_slot(slot, current_user, db)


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
    if slot.farm_id is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Slot is already assigned to a farm")
    if slot.application_id is not None and slot.application and slot.application.farmer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: Slot is tied to another farmer's application")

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
    return _serialize_slot(slot, current_user, db)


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
    if slot.demand_id is not None and (not slot.demand or slot.demand.buyer_id != slot.buyer_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: Slot demand does not belong to your facility")
    if slot.status != "booked" or slot.farm_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot confirm slot with status '{slot.status}'; only 'booked' slots can be confirmed",
        )

    slot.status = "confirmed"
    db.commit()
    db.refresh(slot)
    return _serialize_slot(slot, current_user, db)
