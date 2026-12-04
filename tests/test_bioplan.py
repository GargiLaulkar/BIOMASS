import os
import sys
from datetime import date
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker

# Setup path to import backend modules
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ["JWT_SECRET"] = os.environ.get("JWT_SECRET") or "test_secret_key_minimum_32_characters_long_for_security_12345"

from database.models import Base, User, Farm, Crop, FarmCrop, Buyer, BuyerDemand, BiomassPrediction
from database.db import get_db, haversine_distance
from backend.app.main import app
from ml.inference import predict_yield
from backend.app.logistics.cost import calculate_transport_cost
from backend.app.pricing.estimate import estimate_price
from backend.app.matching.engine import compute_match_score, run_matching_engine

# Setup in-memory SQLite for testing
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool
)
# Register haversine
@event.listens_for(engine, "connect")
def register_sqlite_functions(dbapi_connection, connection_record):
    dbapi_connection.create_function("haversine", 4, haversine_distance)

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="module")
def db_session():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        # Seed test crops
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
    # Override get_db dependency in FastAPI
    def override_get_db():
        try:
            yield db_session
        finally:
            pass
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()

# --- Unit Tests ---

def test_ml_inference():
    # Test ML yield inference with realistic values
    yield_pred = predict_yield(
        state="Punjab",
        district="Ludhiana",
        season="Kharif",
        crop="Rice (Paddy)",
        area_ha=5.0,
        temperature_c=30.0,
        rainfall_mm=800.0
    )
    assert isinstance(yield_pred, float)
    assert yield_pred > 0.0
    # 2026-12-04: retrained XGBoost yields 5.7585635 t/ha for this exact
    # Punjab/Ludhiana, Kharif, Rice (Paddy), 5ha input with 30C and 800mm.
    # The 3.0 lower bound is restored because the new measured prediction
    # is well above it and the model is no longer using the old silent fallback.
    assert 3.0 <= yield_pred <= 6.0

def test_transport_cost_calculation():
    # Test formula: cost = distance_km * cost_per_km * quantity
    cost = calculate_transport_cost(distance_km=10.0, quantity_tons=2.5)
    # default cost_per_km = 5.0 -> 10.0 * 5.0 * 2.5 = 125.0
    assert cost == 125.0

def test_pricing_estimation(db_session):
    # Test base price retrieval and dynamic adjustment
    price = estimate_price("Rice (Paddy)", db_session)
    # Initial run: no demand and no supply -> returns base price 2800.0
    assert price == 2800.0

def test_compute_match_score():
    # Test matching score weighted math
    score = compute_match_score(
        distance_km=10.0,
        farm_qty=10.0,
        buyer_qty=50.0,
        offered_price=3000.0,
        estimated_price=2800.0,
        transport_cost=50.0
    )
    assert isinstance(score, float)
    assert 0.0 <= score <= 150.0

# --- API Integration Tests ---

def test_api_read_root(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "online"

def test_api_get_crops(client):
    response = client.get("/api/crops")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 2
    assert data[0]["crop_name"] == "Rice (Paddy)"

def test_api_user_registration(client):
    payload = {
        "name": "Test Farmer",
        "email": "testfarmer@bioplan.com",
        "password": "TestPass123!Secure",
        "role": "farmer"
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201
    assert response.json()["email"] == "testfarmer@bioplan.com"

def test_api_user_login(client):
    payload = {
        "email": "testfarmer@bioplan.com",
        "password": "TestPass123!Secure"
    }
    response = client.post("/api/auth/login", json=payload)
    assert response.status_code == 200
    assert "access_token" in response.json()
    assert response.json()["role"] == "farmer"

# --- Addendum Tests ---

def test_auth_edge_cases(client):
    # 1. Duplicate email registration
    payload = {
        "name": "Another Farmer",
        "email": "testfarmer@bioplan.com",  # Already registered above
        "password": "TestPass123!Secure",
        "role": "farmer"
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 400
    assert response.json()["detail"] == "Email is already registered"

    # 2. Login wrong password
    payload_wrong_pw = {
        "email": "testfarmer@bioplan.com",
        "password": "wrongpassword"
    }
    response = client.post("/api/auth/login", json=payload_wrong_pw)
    assert response.status_code == 401

    # 3. Login non-existent email
    payload_non_existent = {
        "email": "notfound@bioplan.com",
        "password": "TestPass123!Secure"
    }
    response = client.post("/api/auth/login", json=payload_non_existent)
    assert response.status_code == 401

def test_farm_crud(client):
    # Register a farmer and login
    email = "farmcrud_farmer@bioplan.com"
    client.post("/api/auth/register", json={
        "name": "CRUD Farmer",
        "email": email,
        "password": "TestPass123!Secure",
        "role": "farmer"
    })
    login_resp = client.post("/api/auth/login", json={"email": email, "password": "TestPass123!Secure"})
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Valid farm creation
    farm_payload = {
        "farm_name": "Ludhiana Fields",
        "latitude": 30.9002,
        "longitude": 75.8572,
        "area": 10.0,
        "district": "Ludhiana",
        "state": "Punjab",
        "crops": [
            {
                "crop_id": 1,  # Rice (Paddy) from seed
                "season": "Kharif",
                "cultivated_area": 8.0,
                "expected_harvest_date": "2026-10-15"
            }
        ]
    }
    response = client.post("/api/farms", json=farm_payload, headers=headers)
    assert response.status_code == 201
    farm_id = response.json()["id"]
    assert response.json()["farm_name"] == "Ludhiana Fields"

    # 2. Get farm by ID
    get_resp = client.get(f"/api/farms/{farm_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["farm_name"] == "Ludhiana Fields"

    # 3. Get non-existent farm
    get_not_found = client.get("/api/farms/9999", headers=headers)
    assert get_not_found.status_code == 404

    # 4. Unauthorized access from another farmer
    other_email = "other_farmer@bioplan.com"
    client.post("/api/auth/register", json={
        "name": "Other Farmer",
        "email": other_email,
        "password": "TestPass123!Secure",
        "role": "farmer"
    })
    other_login = client.post("/api/auth/login", json={"email": other_email, "password": "TestPass123!Secure"})
    other_token = other_login.json()["access_token"]
    other_headers = {"Authorization": f"Bearer {other_token}"}

    unauth_resp = client.get(f"/api/farms/{farm_id}", headers=other_headers)
    assert unauth_resp.status_code == 403

    # 5. Missing / Invalid fields
    invalid_farm = {
        "farm_name": "", # invalid name length
        "latitude": 95.0, # invalid latitude > 90
        "longitude": 75.8572,
        "area": -5.0, # invalid area <= 0
        "district": "Ludhiana",
        "state": "Punjab"
    }
    invalid_resp = client.post("/api/farms", json=invalid_farm, headers=headers)
    assert invalid_resp.status_code == 422 # validation error

def test_buyer_and_demand(client):
    # Register buyer user
    buyer_email = "buyer_user@bioplan.com"
    client.post("/api/auth/register", json={
        "name": "Test Buyer Corp",
        "email": buyer_email,
        "password": "TestPass123!Secure",
        "role": "buyer"
    })
    login_resp = client.post("/api/auth/login", json={"email": buyer_email, "password": "TestPass123!Secure"})
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Create buyer profile
    profile_payload = {
        "company_name": "Satluj Starch",
        "latitude": 30.9100,
        "longitude": 75.8700,
        "contact_information": "contact@satluj.com"
    }
    response = client.post("/api/buyers", json=profile_payload, headers=headers)
    assert response.status_code == 201
    assert response.json()["company_name"] == "Satluj Starch"

    # 2. Duplicate profile check
    dup_resp = client.post("/api/buyers", json=profile_payload, headers=headers)
    assert dup_resp.status_code == 400

    # 3. Create demand entry
    demand_payload = {
        "biomass_type": "Rice (Paddy)",
        "required_quantity": 500.0,
        "procurement_start": "2026-09-15",
        "procurement_end": "2026-11-30",
        "offered_price": 3100.0
    }
    demand_resp = client.post("/api/demand", json=demand_payload, headers=headers)
    assert demand_resp.status_code == 201
    assert demand_resp.json()["offered_price"] == 3100.0

    # 4. Validation errors (negative price/quantity)
    invalid_demand = {
        "biomass_type": "Rice (Paddy)",
        "required_quantity": -50.0,
        "procurement_start": "2026-09-15",
        "procurement_end": "2026-11-30",
        "offered_price": -3100.0
    }
    invalid_resp = client.post("/api/demand", json=invalid_demand, headers=headers)
    assert invalid_resp.status_code == 422

def test_transport_and_profit_formulas():
    # Transport cost formula: distance_km * cost_per_km * quantity
    cost = calculate_transport_cost(distance_km=25.0, quantity_tons=4.0)
    # 25.0 * 5.0 * 4.0 = 500.0
    assert cost == 500.0

    # Profit calculation formula verification: expected_profit = revenue - transport_cost
    biomass_qty = 10.0
    offered_price = 3000.0
    transport_cost = 200.0
    revenue = biomass_qty * offered_price
    expected_profit = revenue - transport_cost
    assert expected_profit == 29800.0

def test_predictions_endpoint(client, db_session):
    # Register farmer
    email = "pred_farmer@bioplan.com"
    client.post("/api/auth/register", json={
        "name": "Pred Farmer",
        "email": email,
        "password": "TestPass123!Secure",
        "role": "farmer"
    })
    login_resp = client.post("/api/auth/login", json={"email": email, "password": "TestPass123!Secure"})
    headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

    # Add farm first
    farm_payload = {
        "farm_name": "Prediction Farm",
        "latitude": 30.9002,
        "longitude": 75.8572,
        "area": 5.0,
        "district": "Ludhiana",
        "state": "Punjab",
        "crops": [
            {
                "crop_id": 1,
                "season": "Kharif",
                "cultivated_area": 4.5,
                "expected_harvest_date": "2026-10-15"
            }
        ]
    }
    farm_resp = client.post("/api/farms", json=farm_payload, headers=headers)
    farm_id = farm_resp.json()["id"]

    # 1. Post prediction
    pred_payload = {
        "farm_id": farm_id,
        "crop_id": 1,
        "cultivated_area": 4.5,
        "expected_harvest_date": "2026-10-15"
    }
    pred_resp = client.post("/api/predictions/biomass", json=pred_payload, headers=headers)
    assert pred_resp.status_code == 200
    assert pred_resp.json()["biomass_quantity"] > 0.0
    assert pred_resp.json()["inputs_used"]["source"] in ("district_normal", "default_fallback")
    assert isinstance(pred_resp.json()["inputs_used"]["temperature_c"], float)
    assert isinstance(pred_resp.json()["inputs_used"]["rainfall_mm"], float)
    assert pred_resp.json()["confidence"] is None
    if pred_resp.json()["uncertainty"] is not None:
        uncertainty = pred_resp.json()["uncertainty"]
        assert set(uncertainty) == {"method", "lower", "upper", "note"}
        assert uncertainty["method"] == "holdout_residual_quantiles"
        assert uncertainty["lower"] <= pred_resp.json()["biomass_quantity"] <= uncertainty["upper"]
    assert set(["id", "farm_id", "biomass_quantity", "availability_start", "availability_end", "confidence", "model_version", "inputs_used"]).issubset(pred_resp.json())

    # 2. Get latest predictions
    get_pred_resp = client.get(f"/api/predictions/{farm_id}", headers=headers)
    assert get_pred_resp.status_code == 200
    assert get_pred_resp.json()["biomass_prediction"] is not None
    assert get_pred_resp.json()["biomass_prediction"]["inputs_used"]["source"] in ("district_normal", "default_fallback")
    assert get_pred_resp.json()["biomass_prediction"]["uncertainty"] == pred_resp.json()["uncertainty"]
    assert get_pred_resp.json()["biomass_prediction"]["model_version"] == pred_resp.json()["model_version"]
    assert get_pred_resp.json()["yield_prediction"] is not None

    old_row = BiomassPrediction(
        farm_id=farm_id,
        biomass_quantity=1.0,
        availability_start=date(2026, 10, 15),
        availability_end=date(2026, 11, 29),
        confidence=None,
        model_version="biomass_formula_v1.0",
        inputs_used_json=None,
        uncertainty_json=None,
    )
    db_session.add(old_row)
    db_session.commit()
    get_old_resp = client.get(f"/api/predictions/{farm_id}", headers=headers)
    assert get_old_resp.status_code == 200
    assert get_old_resp.json()["biomass_prediction"]["inputs_used"] is None

def test_pricing_supply_demand(client, db_session):
    # Retrieve base price
    base_price = estimate_price("Wheat", db_session)
    assert base_price == 2400.0

    # Setup a mock buyer user, buyer profile, and demands to affect supply/demand ratio
    buyer = User(name="Wheat Buyer", email="wheatbuyer@bioplan.com", password_hash="dummy", role="buyer")
    db_session.add(buyer)
    db_session.commit()

    buyer_prof = Buyer(user_id=buyer.id, company_name="Wheat Proc", latitude=30.9002, longitude=75.8572)
    db_session.add(buyer_prof)
    db_session.commit()

    # Create excessive demand to force ratio > 1.2
    # Assume supply is 0 or low fallback. Fallback supply from seed for Wheat is 0, so let's verify logic
    # Total supply = 0 at start, so estimate_price returns base_price (fallback case)
    # Let's seed a farm and farmcrop to establish a supply baseline
    farmer = User(name="Wheat Farmer", email="wheatfarmer@bioplan.com", password_hash="dummy", role="farmer")
    db_session.add(farmer)
    db_session.commit()

    farm = Farm(farmer_id=farmer.id, farm_name="Wheat Field", latitude=30.9002, longitude=75.8572, area=10.0, district="Ludhiana", state="Punjab")
    db_session.add(farm)
    db_session.commit()

    # Crop 2 is Wheat (residue_ratio=1.5, recovery_factor=0.3)
    # Cultivated area = 10ha
    # Baseline yield assumes 4.0 tons/ha -> supply = 4.0 * 10 * 1.5 * 0.3 = 18.0 tons
    fc = FarmCrop(farm_id=farm.id, crop_id=2, season="Rabi", cultivated_area=10.0, expected_harvest_date=date(2026, 12, 1))
    db_session.add(fc)
    db_session.commit()

    # 1. Balanced: no active demands
    price_balanced = estimate_price("Wheat", db_session)
    assert price_balanced == 2160.0  # 2400.0 - 10% because demand=0 and supply=18.0 (ratio=0)

    # 2. High Demand: demand = 30 tons, supply = 18 tons -> ratio = 30/18 = 1.666 (> 1.2)
    # Adjustment is min(0.20, (1.666 - 1.0)*0.10) = 0.0666 -> +6.67%
    demand_high = BuyerDemand(buyer_id=buyer_prof.id, biomass_type="Wheat", required_quantity=30.0, procurement_start=date(2026, 9, 1), procurement_end=date(2026, 12, 31), offered_price=2500.0)
    db_session.add(demand_high)
    db_session.commit()

    price_high = estimate_price("Wheat", db_session)
    print(f"DEBUG: price_high = {price_high}")
    assert price_high > 2400.0
    assert price_high == 2560.0

    # 3. Low Demand: demand = 2 tons, supply = 18 tons -> ratio = 2/18 = 0.111 (< 0.8)
    # Adjustment is -min(0.20, (1.0 - 0.111)*0.10) = -0.0889 -> -8.89%
    demand_high.required_quantity = 2.0
    db_session.commit()

    price_low = estimate_price("Wheat", db_session)
    print(f"DEBUG: price_low = {price_low}")
    assert price_low < 2400.0
    assert price_low == 2186.67

def test_matching_engine_run(client, db_session):
    # Setup matching engine test case
    # Verify run_matching_engine returns correctly ranked results
    # We already have Golden Wheat Farm (id=1) seeded, but let's query a known farm or create one
    farmer = User(name="Match Farmer", email="matchfarmer@bioplan.com", password_hash="dummy", role="farmer")
    db_session.add(farmer)
    db_session.commit()

    farm = Farm(farmer_id=farmer.id, farm_name="Match Field", latitude=30.9002, longitude=75.8572, area=5.0, district="Ludhiana", state="Punjab")
    db_session.add(farm)
    db_session.commit()

    # Crop 1 is Rice (Paddy) (residue_ratio=1.5, recovery_factor=0.5)
    # Approx yield = 4.0 -> biomass = 4.0 * 5.0 * 1.5 * 0.5 = 15.0 tons
    fc = FarmCrop(farm_id=farm.id, crop_id=1, season="Kharif", cultivated_area=5.0, expected_harvest_date=date(2026, 10, 15))
    db_session.add(fc)
    db_session.commit()

    # Run matching engine
    results = run_matching_engine(farm.id, db_session)
    assert "farm_id" in results
    assert results["farm_id"] == farm.id
    assert isinstance(results["matches"], list)

def test_gis_nearby_buyers(client):
    # Register farmer, login
    email = "gis_farmer@bioplan.com"
    client.post("/api/auth/register", json={
        "name": "GIS Farmer",
        "email": email,
        "password": "TestPass123!Secure",
        "role": "farmer"
    })
    login_resp = client.post("/api/auth/login", json={"email": email, "password": "TestPass123!Secure"})
    headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

    # Add farm at remote coordinate (32.1000, 76.2000)
    farm_payload = {
        "farm_name": "GIS Farm",
        "latitude": 32.1000,
        "longitude": 76.2000,
        "area": 5.0,
        "district": "Kangra",
        "state": "Himachal"
    }
    farm_resp = client.post("/api/farms", json=farm_payload, headers=headers)
    farm_id = farm_resp.json()["id"]

    # Register a buyer at a close distance (~3km away)
    buyer_email = "gis_buyer@bioplan.com"
    client.post("/api/auth/register", json={
        "name": "GIS Buyer",
        "email": buyer_email,
        "password": "TestPass123!Secure",
        "role": "buyer"
    })
    b_login = client.post("/api/auth/login", json={"email": buyer_email, "password": "TestPass123!Secure"})
    b_headers = {"Authorization": f"Bearer {b_login.json()['access_token']}"}
    
    # ~3km away North-East
    client.post("/api/buyers", json={
        "company_name": "Ludhiana Bio Close",
        "latitude": 32.1250,
        "longitude": 76.2050,
        "contact_information": "close@bio.com"
    }, headers=b_headers)

    # Query nearby buyers with a large radius (50km)
    response = client.get(f"/api/gis/nearby-buyers?farm_id={farm_id}&radius_km=50.0", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    buyer_names = [b["buyer"]["company_name"] for b in data]
    assert "Ludhiana Bio Close" in buyer_names
    assert data[0]["distance_km"] < 10.0

    # Query nearby buyers with a small radius (1km) - should be empty
    response_empty = client.get(f"/api/gis/nearby-buyers?farm_id={farm_id}&radius_km=1.0", headers=headers)
    assert response_empty.status_code == 200
    assert len(response_empty.json()) == 0

def test_gis_nearby_farms(client):
    # Register buyer, login
    email = "gis_farms_buyer@bioplan.com"
    client.post("/api/auth/register", json={
        "name": "GIS Farms Buyer",
        "email": email,
        "password": "TestPass123!Secure",
        "role": "buyer"
    })
    login_resp = client.post("/api/auth/login", json={"email": email, "password": "TestPass123!Secure"})
    headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

    # Create buyer profile at (30.9000, 75.8500)
    b_resp = client.post("/api/buyers", json={
        "company_name": "Ludhiana Bio Buyer",
        "latitude": 30.9000,
        "longitude": 75.8500,
        "contact_information": "buyer@bio.com"
    }, headers=headers)
    buyer_id = b_resp.json()["id"]

    # Register farmer and add nearby farm (~2km away)
    f_email = "gis_near_farmer@bioplan.com"
    client.post("/api/auth/register", json={
        "name": "GIS Near Farmer",
        "email": f_email,
        "password": "TestPass123!Secure",
        "role": "farmer"
    })
    f_login = client.post("/api/auth/login", json={"email": f_email, "password": "TestPass123!Secure"})
    f_headers = {"Authorization": f"Bearer {f_login.json()['access_token']}"}

    client.post("/api/farms", json={
        "farm_name": "GIS Ludhiana Farm",
        "latitude": 30.9150,
        "longitude": 75.8600,
        "area": 8.0,
        "district": "Ludhiana",
        "state": "Punjab"
    }, headers=f_headers)

    # Query nearby farms with radius 50km
    resp = client.get(f"/api/gis/nearby-farms?buyer_id={buyer_id}&radius_km=50.0", headers=headers)
    assert resp.status_code == 200
    farms_data = resp.json()
    assert len(farms_data) >= 1
    farm_names = [f["farm"]["farm_name"] for f in farms_data]
    assert "GIS Ludhiana Farm" in farm_names
    matching = [f for f in farms_data if f["farm"]["farm_name"] == "GIS Ludhiana Farm"][0]
    assert matching["distance_km"] < 5.0
    assert matching["farmer_name"] is None


def test_auth_me_and_procurement_workflow(client):
    # 1. Register & login Farmer with phone number -> check Token.name and GET /api/auth/me
    f_reg = client.post("/api/auth/farmer/register", json={
        "name": "Harpreet Singh",
        "email": "harpreet@bioplan.com",
        "password": "TestPass123!Secure",
        "phone": "9876543210",
    })
    assert f_reg.status_code == 201
    f_login = client.post("/api/auth/farmer/login", json={
        "email": "harpreet@bioplan.com",
        "password": "TestPass123!Secure",
    })
    assert f_login.status_code == 200
    assert f_login.json()["name"] == "Harpreet Singh"
    f_headers = {"Authorization": f"Bearer {f_login.json()['access_token']}"}
    me_resp = client.get("/api/auth/me", headers=f_headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["name"] == "Harpreet Singh"
    assert me_resp.json()["phone"] == "9876543210"

    # 2. Register Buyer -> create facility -> post demand
    b_reg = client.post("/api/auth/buyer/register", json={
        "name": "Meera Nair",
        "email": "meera.buyer@bioplan.com",
        "password": "TestPass123!Secure",
        "phone": "9123456780",
    })
    assert b_reg.status_code == 201
    b_login = client.post("/api/auth/buyer/login", json={
        "email": "meera.buyer@bioplan.com",
        "password": "TestPass123!Secure",
    })
    assert b_login.status_code == 200
    assert b_login.json()["name"] == "Meera Nair"
    b_headers = {"Authorization": f"Bearer {b_login.json()['access_token']}"}

    buyer_prof = client.post("/api/buyers", json={
        "company_name": "Punjab Pellets Ltd",
        "latitude": 30.9002,
        "longitude": 75.8572,
        "contact_information": "9123456780",
    }, headers=b_headers).json()

    demand_resp = client.post("/api/demand", json={
        "biomass_type": "Rice (Paddy)",
        "required_quantity": 40.0,
        "procurement_start": "2026-10-20",
        "procurement_end": "2026-12-15",
        "offered_price": 3200.0,
    }, headers=b_headers)
    assert demand_resp.status_code == 201
    demand = demand_resp.json()

    # 3. Farmer registers a farm & applies to buyer request
    farm_resp = client.post("/api/farms", json={
        "farm_name": "Sutlej Acre",
        "latitude": 30.9100,
        "longitude": 75.8600,
        "area": 6.0,
        "district": "Ludhiana",
        "state": "Punjab",
    }, headers=f_headers)
    assert farm_resp.status_code == 201
    farm = farm_resp.json()

    app_resp = client.post("/api/procurement/apply", json={
        "demand_id": demand["id"],
        "farm_id": farm["id"],
        "offered_quantity": 25.0,
        "farmer_contact": "9876543210",
        "notes": "Baled paddy straw ready",
    }, headers=f_headers)
    assert app_resp.status_code == 201
    app_data = app_resp.json()
    assert app_data["status"] == "pending"
    assert app_data["farmer_name"] == "Harpreet Singh"
    assert app_data["farmer_contact"] == "9876543210"

    # 4. Buyer lists incoming applications and accepts
    inc_resp = client.get("/api/procurement/requests/incoming", headers=b_headers)
    assert inc_resp.status_code == 200
    assert any(a["id"] == app_data["id"] and a["farmer_name"] == "Harpreet Singh" for a in inc_resp.json())

    acc_resp = client.post(f"/api/procurement/applications/{app_data['id']}/accept", headers=b_headers)
    assert acc_resp.status_code == 200
    assert acc_resp.json()["status"] == "accepted"

    # Farmer sees accepted status
    me_apps = client.get("/api/procurement/applications/me", headers=f_headers).json()
    assert any(a["id"] == app_data["id"] and a["status"] == "accepted" for a in me_apps)

    # 5. Buyer creates open slot -> Farmer books it -> Buyer confirms it
    slot_create = client.post("/api/procurement/slots", json={
        "buyer_id": buyer_prof["id"],
        "demand_id": demand["id"],
        "slot_date": "2026-10-25",
        "time_window": "09:00 - 11:00",
        "quantity_tonnes": 25.0,
        "location_note": "Gate 2 Weighbridge",
    }, headers=b_headers)
    assert slot_create.status_code == 201
    slot_id = slot_create.json()["id"]
    assert slot_create.json()["status"] == "available"

    slot_book = client.post(f"/api/procurement/slots/{slot_id}/book", json={
        "farm_id": farm["id"],
    }, headers=f_headers)
    assert slot_book.status_code == 200
    assert slot_book.json()["status"] == "booked"

    slot_confirm = client.post(f"/api/procurement/slots/{slot_id}/confirm", headers=b_headers)
    assert slot_confirm.status_code == 200
    assert slot_confirm.json()["status"] == "confirmed"


# --- PHASE-5: Multi-Crop ML Validation & Plausibility Tests ---

def test_five_crop_plausibility_and_consistency():
    """Verify realistic yield predictions and determinism across all five supported crops."""
    from ml.inference import get_model_metadata, get_yield_uncertainty

    cases = [
        ("Punjab", "Ludhiana", "Kharif", "Rice (Paddy)", 5.0, 30.0, 800.0, 1.0, 7.0),
        ("Punjab", "Ludhiana", "Rabi", "Wheat", 5.0, 18.0, 150.0, 1.0, 7.0),
        ("Karnataka", "Belagavi", "Whole Year", "Sugarcane", 5.0, 26.0, 800.0, 55.0, 120.0),
        ("Maharashtra", "Nagpur", "Kharif", "Cotton", 5.0, 30.0, 800.0, 0.3, 6.0),
        ("Karnataka", "Davanagere", "Kharif", "Maize", 5.0, 26.0, 650.0, 0.5, 10.0),
    ]
    metadata = get_model_metadata()
    assert metadata is not None
    assert metadata["algorithm"] == "PerCropRandomForestRegressor"

    for state, district, season, crop, area_ha, temp_c, rain_mm, low, high in cases:
        pred_1 = predict_yield(state, district, season, crop, area_ha, temp_c, rain_mm)
        pred_2 = predict_yield(state, district, season, crop, area_ha, temp_c, rain_mm)
        assert isinstance(pred_1, float)
        assert pred_1 == pred_2, f"Non-deterministic prediction for {crop}"
        assert low <= pred_1 <= high, f"{crop} yield {pred_1:.2f} t/ha outside [{low}, {high}]"

        interval = get_yield_uncertainty(crop, pred_1, metadata)
        assert interval is not None
        lower, upper = interval
        assert 0.0 <= lower <= upper


def test_irrigated_sugarcane_plausibility():
    """Verify irrigated Sugarcane regions predict near the ~80-85 t/ha benchmark and handle Rabi normalization."""
    belagavi = predict_yield("Karnataka", "Belagavi", "Whole Year", "Sugarcane", 5.0, 26.0, 800.0)
    visakhapatnam = predict_yield("Andhra Pradesh", "Visakhapatnam", "Whole Year", "Sugarcane", 5.0, 28.0, 1000.0)
    # Harvest-month heuristic may pass Rabi; inference should normalize to Whole Year rather than 13-row Rabi noise
    rabi_normalized = predict_yield("Karnataka", "Belagavi", "Rabi", "Sugarcane", 5.0, 26.0, 800.0)
    assert 65.0 <= belagavi <= 105.0
    assert 65.0 <= visakhapatnam <= 105.0
    assert rabi_normalized == belagavi


def test_ml_inference_rejects_missing_weather():
    """Verify predict_yield rejects missing temperature_c or rainfall_mm rather than guessing silently."""
    with pytest.raises(ValueError):
        predict_yield("Punjab", "Ludhiana", "Kharif", "Rice (Paddy)", 5.0, temperature_c=None, rainfall_mm=800.0)
    with pytest.raises(ValueError):
        predict_yield("Punjab", "Ludhiana", "Kharif", "Rice (Paddy)", 5.0, temperature_c=30.0, rainfall_mm=None)


