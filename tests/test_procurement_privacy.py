import os
import sys
from datetime import date
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker

os.environ["JWT_SECRET"] = os.environ.get("JWT_SECRET") or "test_secret_key_minimum_32_characters_long_for_security_12345"

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database.models import Base, Crop, BiomassPrediction
from database.db import get_db, haversine_distance
from backend.app.main import app
from backend.app.api.auth import reset_rate_limiters

SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


@event.listens_for(engine, "connect")
def register_sqlite_functions(dbapi_connection, connection_record):
    dbapi_connection.create_function("haversine", 4, haversine_distance)


TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="module")
def db_session():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        rice = Crop(crop_name="Rice (Paddy)", residue_ratio=1.5, recovery_factor=0.5)
        wheat = Crop(crop_name="Wheat", residue_ratio=1.5, recovery_factor=0.3)
        db.add_all([rice, wheat])
        db.commit()
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="module")
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def clean_rate_limiters():
    reset_rate_limiters()
    yield
    reset_rate_limiters()


def _register_and_login(client, role: str, name: str, email: str, phone: str | None = None, password: str = "StrongPass2026!"):
    payload = {
        "name": name,
        "email": email,
        "password": password,
    }
    if phone is not None:
        payload["phone"] = phone
    r_reg = client.post(f"/api/auth/{role}/register", json=payload)
    assert r_reg.status_code == 201, r_reg.text
    r_login = client.post(f"/api/auth/{role}/login", json={"email": email, "password": password})
    assert r_login.status_code == 200, r_login.text
    return r_reg.json(), {"Authorization": f"Bearer {r_login.json()['access_token']}"}


def _create_buyer_with_demand(client, headers, company_name: str, lat: float = 30.9000, lon: float = 75.8500):
    b_resp = client.post(
        "/api/buyers",
        json={
            "company_name": company_name,
            "latitude": lat,
            "longitude": lon,
            "contact_information": f"{company_name.lower().replace(' ', '_')}@bio.com",
        },
        headers=headers,
    )
    assert b_resp.status_code == 201, b_resp.text
    buyer = b_resp.json()

    d_resp = client.post(
        "/api/demand",
        json={
            "biomass_type": "Rice (Paddy)",
            "required_quantity": 100.0,
            "procurement_start": "2026-10-15",
            "procurement_end": "2026-12-30",
            "offered_price": 3000.0,
        },
        headers=headers,
    )
    assert d_resp.status_code == 201, d_resp.text
    return buyer, d_resp.json()


def _create_farm(client, headers, farm_name: str, lat: float = 30.9147, lon: float = 75.8643):
    f_resp = client.post(
        "/api/farms",
        json={
            "farm_name": farm_name,
            "latitude": lat,
            "longitude": lon,
            "area": 6.0,
            "district": "Ludhiana",
            "state": "Punjab",
            "crops": [
                {
                    "crop_id": 1,
                    "season": "Kharif",
                    "cultivated_area": 5.0,
                    "expected_harvest_date": "2026-10-20",
                }
            ],
        },
        headers=headers,
    )
    assert f_resp.status_code == 201, f_resp.text
    return f_resp.json()


def test_defect1_buyer_cannot_create_slot_for_farm_without_application(client):
    """Defect 1: A buyer cannot create a slot naming a farm_id that never applied to that buyer's demand."""
    _, buyer_headers = _register_and_login(client, "buyer", "Buyer D1", "d1_buyer@bio.com")
    buyer, demand = _create_buyer_with_demand(client, buyer_headers, "D1 Energy")

    _, farmer_headers = _register_and_login(client, "farmer", "Farmer D1", "d1_farmer@farm.com", phone="9876500001")
    farm = _create_farm(client, farmer_headers, "D1 Secret Farm")

    resp = client.post(
        "/api/procurement/slots",
        json={
            "buyer_id": buyer["id"],
            "demand_id": demand["id"],
            "farm_id": farm["id"],
            "slot_date": "2026-11-01",
            "time_window": "09:00 AM - 12:00 PM",
            "quantity_tonnes": 10.0,
        },
        headers=buyer_headers,
    )
    assert resp.status_code in (403, 404), f"Expected 403/404 when farm never applied, got {resp.status_code}: {resp.text}"


def test_defect1_buyer_slot_for_pending_application_hides_contact_and_farm_details(client):
    """Defect 1: Even when a pending application exists, slot response must not leak farmer phone or farm details until accepted."""
    _, buyer_headers = _register_and_login(client, "buyer", "Buyer D1b", "d1b_buyer@bio.com")
    buyer, demand = _create_buyer_with_demand(client, buyer_headers, "D1b Energy")

    _, farmer_headers = _register_and_login(client, "farmer", "Farmer D1b", "d1b_farmer@farm.com", phone="9876500002")
    farm = _create_farm(client, farmer_headers, "D1b Pending Farm")

    app_resp = client.post(
        "/api/procurement/apply",
        json={
            "demand_id": demand["id"],
            "farm_id": farm["id"],
            "offered_quantity": 12.0,
            "farmer_contact": "9876500002",
        },
        headers=farmer_headers,
    )
    assert app_resp.status_code == 201, app_resp.text

    # Before acceptance, incoming requests must also hide farmer_contact
    inc_pending = client.get("/api/procurement/requests/incoming", headers=buyer_headers)
    assert inc_pending.status_code == 200
    pending_row = [a for a in inc_pending.json() if a["id"] == app_resp.json()["id"]][0]
    assert pending_row["farmer_contact"] is None

    slot_resp = client.post(
        "/api/procurement/slots",
        json={
            "buyer_id": buyer["id"],
            "demand_id": demand["id"],
            "farm_id": farm["id"],
            "slot_date": "2026-11-02",
            "time_window": "09:00 AM - 12:00 PM",
            "quantity_tonnes": 12.0,
        },
        headers=buyer_headers,
    )
    assert slot_resp.status_code == 201, slot_resp.text
    data = slot_resp.json()
    assert data["farmer_contact"] is None
    assert data["farmer_name"] is None
    assert data["farm_name"] is None
    assert data["farm_district"] is None
    assert data["farm_state"] is None


def test_defect2_application_id_validated_and_slot_contact_isolated(client):
    """Defect 2: application_id must exist & belong to caller; other farmers never see farmer_contact on slots."""
    _, buyer_a_headers = _register_and_login(client, "buyer", "Buyer D2A", "d2a_buyer@bio.com")
    buyer_a, demand_a = _create_buyer_with_demand(client, buyer_a_headers, "D2A Bio")

    _, buyer_b_headers = _register_and_login(client, "buyer", "Buyer D2B", "d2b_buyer@bio.com")
    buyer_b, demand_b = _create_buyer_with_demand(client, buyer_b_headers, "D2B Bio")

    _, farmer1_headers = _register_and_login(client, "farmer", "Farmer D2-1", "d2_f1@farm.com", phone="9876500011")
    farm1 = _create_farm(client, farmer1_headers, "D2 Farm 1")

    _, farmer2_headers = _register_and_login(client, "farmer", "Farmer D2-2", "d2_f2@farm.com", phone="9876500012")
    farm2 = _create_farm(client, farmer2_headers, "D2 Farm 2")

    # Farmer 1 applies to Buyer B's demand (accepted)
    app_b = client.post(
        "/api/procurement/apply",
        json={
            "demand_id": demand_b["id"],
            "farm_id": farm1["id"],
            "offered_quantity": 20.0,
            "farmer_contact": "9876500011",
        },
        headers=farmer1_headers,
    ).json()
    assert client.post(f"/api/procurement/applications/{app_b['id']}/accept", headers=buyer_b_headers).status_code == 200

    # (a) Buyer A cannot pass Buyer B's application_id
    r_cross_buyer = client.post(
        "/api/procurement/slots",
        json={
            "demand_id": demand_a["id"],
            "application_id": app_b["id"],
            "slot_date": "2026-11-03",
            "time_window": "09:00 AM - 12:00 PM",
            "quantity_tonnes": 10.0,
        },
        headers=buyer_a_headers,
    )
    assert r_cross_buyer.status_code in (403, 404), f"Buyer A stole Buyer B's application_id: {r_cross_buyer.status_code} {r_cross_buyer.text}"

    # (b) Farmer 2 cannot pass Farmer 1's application_id
    r_cross_farmer = client.post(
        "/api/procurement/slots",
        json={
            "demand_id": demand_b["id"],
            "farm_id": farm2["id"],
            "application_id": app_b["id"],
            "slot_date": "2026-11-03",
            "time_window": "09:00 AM - 12:00 PM",
            "quantity_tonnes": 10.0,
        },
        headers=farmer2_headers,
    )
    assert r_cross_farmer.status_code in (400, 403, 404), f"Farmer 2 stole Farmer 1's application_id: {r_cross_farmer.status_code} {r_cross_farmer.text}"

    # (c) Non-existent application_id -> 404
    r_missing = client.post(
        "/api/procurement/slots",
        json={
            "demand_id": demand_b["id"],
            "application_id": 999999,
            "slot_date": "2026-11-03",
            "time_window": "09:00 AM - 12:00 PM",
            "quantity_tonnes": 10.0,
        },
        headers=buyer_b_headers,
    )
    assert r_missing.status_code == 404, f"Expected 404 for nonexistent application_id, got {r_missing.status_code}"

    # (d) Buyer B creates a slot with valid application_id; Buyer B sees contact, Farmer 1 sees contact, Farmer 2 never sees it
    r_valid_slot = client.post(
        "/api/procurement/slots",
        json={
            "demand_id": demand_b["id"],
            "farm_id": farm1["id"],
            "application_id": app_b["id"],
            "slot_date": "2026-11-04",
            "time_window": "09:00 AM - 12:00 PM",
            "quantity_tonnes": 10.0,
        },
        headers=buyer_b_headers,
    )
    assert r_valid_slot.status_code == 201, r_valid_slot.text
    assert r_valid_slot.json()["farmer_contact"] == "9876500011"

    # Also test an available open slot created by Buyer B: Farmer 2 sees NO farmer_contact anywhere in GET /slots
    r_open = client.post(
        "/api/procurement/slots",
        json={
            "demand_id": demand_b["id"],
            "slot_date": "2026-11-05",
            "time_window": "12:00 PM - 03:00 PM",
            "quantity_tonnes": 15.0,
        },
        headers=buyer_b_headers,
    )
    assert r_open.status_code == 201

    f2_slots = client.get("/api/procurement/slots", headers=farmer2_headers).json()
    for s in f2_slots:
        assert s["farmer_contact"] is None, f"Farmer 2 saw farmer_contact in slot {s}"

    f1_slots = client.get("/api/procurement/slots", headers=farmer1_headers).json()
    matching_f1 = [s for s in f1_slots if s["id"] == r_valid_slot.json()["id"]]
    assert len(matching_f1) == 1
    assert matching_f1[0]["farmer_contact"] == "9876500011"


def test_defect3_nearby_farms_redacted_before_acceptance_and_revealed_after(client, db_session):
    """Defect 3 (D-01/D-02): nearby-farms returns reduced approximate farm view until application is accepted."""
    _, buyer_headers = _register_and_login(client, "buyer", "Buyer D3", "d3_buyer@bio.com")
    buyer, demand = _create_buyer_with_demand(client, buyer_headers, "D3 BioPower", lat=30.9000, lon=75.8500)

    farmer_user, farmer_headers = _register_and_login(client, "farmer", "Harjit D3", "d3_farmer@farm.com", phone="9876500022")
    farm = _create_farm(client, farmer_headers, "D3 Precision Farm", lat=30.9147, lon=75.8643)

    db_session.add(
        BiomassPrediction(
            farm_id=farm["id"],
            biomass_quantity=22.5,
            availability_start=date(2026, 10, 20),
            availability_end=date(2026, 12, 4),
            confidence=None,
            model_version="test_v1",
        )
    )
    db_session.commit()

    # 1. Before any application: PII nulled, coords rounded to 2 decimals, location_approximate=True
    r_before = client.get(f"/api/gis/nearby-farms?buyer_id={buyer['id']}&radius_km=50", headers=buyer_headers)
    assert r_before.status_code == 200
    hits = [item for item in r_before.json() if item["farm"]["id"] == farm["id"]]
    assert len(hits) == 1
    hit = hits[0]
    assert hit["farmer_name"] is None
    assert hit["farmer_contact"] is None
    assert hit["farm"]["farmer_id"] is None
    assert hit["farm"]["district"] == "Ludhiana"
    assert hit["farm"]["state"] == "Punjab"
    assert hit["farm"]["farm_name"] == "D3 Precision Farm"
    assert len(hit["farm"]["farm_crops"]) >= 1
    assert hit["farm"]["biomass_predictions"][0]["biomass_quantity"] == 22.5
    assert hit["distance_km"] < 10.0
    assert hit["farm"]["latitude"] == 30.91
    assert hit["farm"]["longitude"] == 75.86
    assert hit["farm"]["location_approximate"] is True
    assert hit["location_approximate"] is True

    # 2. Pending application: still redacted and approximate
    app_resp = client.post(
        "/api/procurement/apply",
        json={
            "demand_id": demand["id"],
            "farm_id": farm["id"],
            "offered_quantity": 20.0,
            "farmer_contact": "9876500022",
        },
        headers=farmer_headers,
    )
    assert app_resp.status_code == 201
    app_id = app_resp.json()["id"]

    r_pending = client.get(f"/api/gis/nearby-farms?buyer_id={buyer['id']}&radius_km=50", headers=buyer_headers)
    hit_pending = [item for item in r_pending.json() if item["farm"]["id"] == farm["id"]][0]
    assert hit_pending["farmer_name"] is None
    assert hit_pending["farmer_contact"] is None
    assert hit_pending["farm"]["farmer_id"] is None
    assert hit_pending["farm"]["location_approximate"] is True

    # 3. After accepted application: buyer sees farmer name, contact, farmer_id, and exact coordinates
    acc_resp = client.post(f"/api/procurement/applications/{app_id}/accept", headers=buyer_headers)
    assert acc_resp.status_code == 200

    r_after = client.get(f"/api/gis/nearby-farms?buyer_id={buyer['id']}&radius_km=50", headers=buyer_headers)
    assert r_after.status_code == 200
    hit_after = [item for item in r_after.json() if item["farm"]["id"] == farm["id"]][0]
    assert hit_after["farmer_name"] == "Harjit D3"
    assert hit_after["farmer_contact"] == "9876500022"
    assert hit_after["farm"]["farmer_id"] == farmer_user["id"]
    assert hit_after["farm"]["latitude"] == 30.9147
    assert hit_after["farm"]["longitude"] == 75.8643
    assert hit_after["farm"]["location_approximate"] is False
    assert hit_after["location_approximate"] is False


def test_defect4_state_transitions_and_buyer_demand_ownership(client):
    """Defect 4: Invalid state transitions (accepted->rejected, available->confirmed) and buyer/demand mismatch are blocked."""
    _, buyer_a_headers = _register_and_login(client, "buyer", "Buyer D4A", "d4a_buyer@bio.com")
    buyer_a, demand_a = _create_buyer_with_demand(client, buyer_a_headers, "D4A Bio")

    _, buyer_b_headers = _register_and_login(client, "buyer", "Buyer D4B", "d4b_buyer@bio.com")
    buyer_b, _ = _create_buyer_with_demand(client, buyer_b_headers, "D4B Bio")

    _, farmer_headers = _register_and_login(client, "farmer", "Farmer D4", "d4_farmer@farm.com", phone="9876500031")
    farm = _create_farm(client, farmer_headers, "D4 Farm")

    app_data = client.post(
        "/api/procurement/apply",
        json={
            "demand_id": demand_a["id"],
            "farm_id": farm["id"],
            "offered_quantity": 10.0,
            "farmer_contact": "9876500031",
        },
        headers=farmer_headers,
    ).json()

    # Accept pending -> accepted (200), then reject accepted -> rejected must fail (400/409)
    assert client.post(f"/api/procurement/applications/{app_data['id']}/accept", headers=buyer_a_headers).status_code == 200
    r_flip = client.post(f"/api/procurement/applications/{app_data['id']}/reject", headers=buyer_a_headers)
    assert r_flip.status_code in (400, 409), f"Expected 400/409 for accepted->rejected, got {r_flip.status_code}"

    # Re-accepting an accepted application must fail (400/409)
    r_reaccept = client.post(f"/api/procurement/applications/{app_data['id']}/accept", headers=buyer_a_headers)
    assert r_reaccept.status_code in (400, 409)

    # Buyer creates an available slot (unbooked) and tries to confirm it -> must fail (400/409)
    open_slot = client.post(
        "/api/procurement/slots",
        json={
            "demand_id": demand_a["id"],
            "slot_date": "2026-11-10",
            "time_window": "09:00 AM - 12:00 PM",
            "quantity_tonnes": 10.0,
        },
        headers=buyer_a_headers,
    ).json()
    assert open_slot["status"] == "available"

    r_confirm_unbooked = client.post(f"/api/procurement/slots/{open_slot['id']}/confirm", headers=buyer_a_headers)
    assert r_confirm_unbooked.status_code in (400, 409), (
        f"Expected 400/409 when confirming unbooked slot, got {r_confirm_unbooked.status_code}"
    )

    # Buyer B cannot create a slot referencing Buyer A's demand_id
    r_wrong_demand = client.post(
        "/api/procurement/slots",
        json={
            "buyer_id": buyer_b["id"],
            "demand_id": demand_a["id"],
            "slot_date": "2026-11-10",
            "time_window": "09:00 AM - 12:00 PM",
            "quantity_tonnes": 10.0,
        },
        headers=buyer_b_headers,
    )
    assert r_wrong_demand.status_code in (403, 404)

    # Farmer cannot pass mismatched buyer_id vs demand_id's buyer
    r_mismatch = client.post(
        "/api/procurement/slots",
        json={
            "buyer_id": buyer_b["id"],
            "demand_id": demand_a["id"],
            "farm_id": farm["id"],
            "slot_date": "2026-11-10",
            "time_window": "09:00 AM - 12:00 PM",
            "quantity_tonnes": 10.0,
        },
        headers=farmer_headers,
    )
    assert r_mismatch.status_code in (400, 403), f"Expected 400/403 for buyer_id != demand.buyer_id, got {r_mismatch.status_code}"


def test_defect5_no_user_phone_fallback_when_farmer_contact_empty(client):
    """Defect 5: User.phone must never be used as fallback when farmer_contact is empty."""
    _, buyer_headers = _register_and_login(client, "buyer", "Buyer D5", "d5_buyer@bio.com")
    buyer, demand = _create_buyer_with_demand(client, buyer_headers, "D5 Bio", lat=30.9000, lon=75.8500)

    _, farmer_headers = _register_and_login(client, "farmer", "Farmer D5", "d5_farmer@farm.com", phone="9876500044")
    farm = _create_farm(client, farmer_headers, "D5 Farm", lat=30.9120, lon=75.8620)

    app_resp = client.post(
        "/api/procurement/apply",
        json={
            "demand_id": demand["id"],
            "farm_id": farm["id"],
            "offered_quantity": 10.0,
            "farmer_contact": None,
        },
        headers=farmer_headers,
    )
    assert app_resp.status_code == 201
    assert app_resp.json()["farmer_contact"] is None

    app_id = app_resp.json()["id"]
    assert client.post(f"/api/procurement/applications/{app_id}/accept", headers=buyer_headers).status_code == 200

    inc = client.get("/api/procurement/requests/incoming", headers=buyer_headers).json()
    matched_app = [a for a in inc if a["id"] == app_id][0]
    assert matched_app["farmer_contact"] is None

    nearby = client.get(f"/api/gis/nearby-farms?buyer_id={buyer['id']}&radius_km=50", headers=buyer_headers).json()
    matched_nearby = [item for item in nearby if item["farm"]["id"] == farm["id"]][0]
    assert matched_nearby["farmer_contact"] is None

    slot = client.post(
        "/api/procurement/slots",
        json={
            "demand_id": demand["id"],
            "farm_id": farm["id"],
            "application_id": app_id,
            "slot_date": "2026-11-11",
            "time_window": "09:00 AM - 12:00 PM",
            "quantity_tonnes": 10.0,
        },
        headers=buyer_headers,
    )
    assert slot.status_code == 201
    assert slot.json()["farmer_contact"] is None


def test_farmer_can_create_and_claim_slot_without_application_with_ownership_check(client):
    """Per Answer #3: Farmers can create/claim slots without an application, but farm_id ownership is enforced."""
    _, buyer_headers = _register_and_login(client, "buyer", "Buyer FFlow", "fflow_buyer@bio.com")
    buyer, demand = _create_buyer_with_demand(client, buyer_headers, "FFlow Bio")

    _, f1_headers = _register_and_login(client, "farmer", "Farmer F1", "fflow_f1@farm.com", phone="9876500051")
    farm1 = _create_farm(client, f1_headers, "FFlow Farm 1")

    _, f2_headers = _register_and_login(client, "farmer", "Farmer F2", "fflow_f2@farm.com", phone="9876500052")
    farm2 = _create_farm(client, f2_headers, "FFlow Farm 2")

    # Farmer 1 creates slot directly without applying -> 201
    r_f1_slot = client.post(
        "/api/procurement/slots",
        json={
            "demand_id": demand["id"],
            "farm_id": farm1["id"],
            "slot_date": "2026-11-12",
            "time_window": "09:00 AM - 12:00 PM",
            "quantity_tonnes": 8.0,
        },
        headers=f1_headers,
    )
    assert r_f1_slot.status_code == 201, r_f1_slot.text
    assert r_f1_slot.json()["farmer_contact"] is None

    # Farmer 2 cannot create a slot using Farmer 1's farm_id -> 403
    r_f2_steal = client.post(
        "/api/procurement/slots",
        json={
            "demand_id": demand["id"],
            "farm_id": farm1["id"],
            "slot_date": "2026-11-12",
            "time_window": "09:00 AM - 12:00 PM",
            "quantity_tonnes": 8.0,
        },
        headers=f2_headers,
    )
    assert r_f2_steal.status_code == 403

    # Buyer creates open slot; Farmer 2 claims it with farm2 (no application required) -> 200; Buyer confirms -> 200
    open_slot = client.post(
        "/api/procurement/slots",
        json={
            "demand_id": demand["id"],
            "slot_date": "2026-11-13",
            "time_window": "12:00 PM - 03:00 PM",
            "quantity_tonnes": 10.0,
        },
        headers=buyer_headers,
    ).json()

    r_claim = client.post(
        f"/api/procurement/slots/{open_slot['id']}/book",
        json={"farm_id": farm2["id"]},
        headers=f2_headers,
    )
    assert r_claim.status_code == 200, r_claim.text
    assert r_claim.json()["status"] == "booked"

    # Buyer confirms booked slot -> 200, and still no farmer_contact because there was no accepted application
    r_conf = client.post(f"/api/procurement/slots/{open_slot['id']}/confirm", headers=buyer_headers)
    assert r_conf.status_code == 200
    assert r_conf.json()["status"] == "confirmed"
    assert r_conf.json()["farmer_contact"] is None
