import os
import sys
from datetime import date, timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker

# Set a valid secure test key before any imports
os.environ["JWT_SECRET"] = os.environ.get("JWT_SECRET") or "test_secret_key_minimum_32_characters_long_for_security_12345"

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database.models import Base, User, Farm, Crop, FarmCrop, Buyer, BuyerDemand, BiomassPrediction
from database.db import get_db, haversine_distance
from backend.app.main import app
from backend.app.auth_utils import get_password_hash, create_access_token, create_password_reset_token
from backend.app.api.auth import reset_rate_limiters

# Setup in-memory SQLite for testing
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool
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
        # Seed test crops
        rice = Crop(crop_name="Rice (Paddy)", residue_ratio=1.5, recovery_factor=0.5)
        wheat = Crop(crop_name="Wheat", residue_ratio=1.5, recovery_factor=0.3)
        db.add_all([rice, wheat])
        db.commit()

        # Seed users
        farmer_a = User(
            name="Farmer Alice",
            email="alice@farm.com",
            password_hash=get_password_hash("ValidPass123!"),
            role="farmer"
        )
        farmer_b = User(
            name="Farmer Bob",
            email="bob@farm.com",
            password_hash=get_password_hash("ValidPass123!"),
            role="farmer"
        )
        buyer_c = User(
            name="Buyer Charlie",
            email="charlie@buyer.com",
            password_hash=get_password_hash("ValidPass123!"),
            role="buyer"
        )
        db.add_all([farmer_a, farmer_b, buyer_c])
        db.commit()

        # Seed farm for Alice
        farm_alice = Farm(
            farmer_id=farmer_a.id,
            farm_name="Alice Green Acres",
            latitude=30.9010,
            longitude=75.8573,
            area=10.0,
            district="Ludhiana",
            state="Punjab"
        )
        # Seed farm for Bob
        farm_bob = Farm(
            farmer_id=farmer_b.id,
            farm_name="Bob Golden Fields",
            latitude=30.9100,
            longitude=75.8600,
            area=8.0,
            district="Ludhiana",
            state="Punjab"
        )
        db.add_all([farm_alice, farm_bob])
        db.commit()

        # Seed farm crop for Alice
        fc_alice = FarmCrop(
            farm_id=farm_alice.id,
            crop_id=rice.id,
            season="Kharif",
            cultivated_area=5.0,
            expected_harvest_date=date(2026, 11, 20)
        )
        db.add(fc_alice)

        # Seed buyer profile and demand for Charlie
        buyer_profile = Buyer(
            user_id=buyer_c.id,
            company_name="Charlie BioPower Ltd",
            latitude=30.9500,
            longitude=75.8700,
            contact_information="charlie_private@biopower.com / +91-9876543210"
        )
        db.add(buyer_profile)
        db.commit()

        demand = BuyerDemand(
            buyer_id=buyer_profile.id,
            biomass_type="Rice (Paddy)",
            required_quantity=50.0,
            procurement_start=date(2026, 11, 1),
            procurement_end=date(2026, 12, 31),
            offered_price=2900.0
        )
        db.add(demand)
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

@pytest.fixture(scope="module")
def alice_token(db_session):
    alice = db_session.query(User).filter(User.email == "alice@farm.com").first()
    return create_access_token(
        {"sub": alice.email, "role": alice.role, "user_id": alice.id, "type": "access"},
        password_hash=alice.password_hash,
    )

@pytest.fixture(scope="module")
def bob_token(db_session):
    bob = db_session.query(User).filter(User.email == "bob@farm.com").first()
    return create_access_token(
        {"sub": bob.email, "role": bob.role, "user_id": bob.id, "type": "access"},
        password_hash=bob.password_hash,
    )

@pytest.fixture(scope="module")
def charlie_token(db_session):
    charlie = db_session.query(User).filter(User.email == "charlie@buyer.com").first()
    return create_access_token(
        {"sub": charlie.email, "role": charlie.role, "user_id": charlie.id, "type": "access"},
        password_hash=charlie.password_hash,
    )


# --- SEC-04 Tests: Endpoints must not be publicly accessible ---

def test_unauthenticated_buyer_endpoints_blocked(client):
    """SEC-04: Buyer endpoints must require authentication."""
    r1 = client.get("/api/buyers/1")
    assert r1.status_code == 401, f"Expected 401 for GET /api/buyers/1, got {r1.status_code}"

    r2 = client.get("/api/demand")
    assert r2.status_code == 401, f"Expected 401 for GET /api/demand, got {r2.status_code}"

    r3 = client.get("/api/demand/buyer/1")
    assert r3.status_code == 401, f"Expected 401 for GET /api/demand/buyer/1, got {r3.status_code}"

def test_buyer_contact_info_redacted_for_non_owner(client, alice_token, charlie_token, db_session):
    """SEC-04: Non-owner gets redacted contact info, while owner gets full contact info."""
    charlie = db_session.query(User).filter(User.email == "charlie@buyer.com").first()
    buyer = db_session.query(Buyer).filter(Buyer.user_id == charlie.id).first()
    
    # Alice (farmer/other user) requests Charlie's profile
    r_alice = client.get(f"/api/buyers/{buyer.id}", headers={"Authorization": f"Bearer {alice_token}"})
    assert r_alice.status_code == 200
    alice_view = r_alice.json()
    assert "charlie_private@biopower.com" not in (alice_view.get("contact_information") or "")
    
    # Charlie (owner) requests his own profile
    r_charlie = client.get(f"/api/buyers/{buyer.id}", headers={"Authorization": f"Bearer {charlie_token}"})
    assert r_charlie.status_code == 200
    charlie_view = r_charlie.json()
    assert "charlie_private@biopower.com" in charlie_view.get("contact_information")

def test_unauthenticated_prediction_and_gis_blocked(client):
    """Endpoints must require authentication."""
    r1 = client.get("/api/predictions/1")
    assert r1.status_code == 401

    r2 = client.post("/api/predictions/biomass", json={
        "farm_id": 1,
        "crop_id": 1,
        "cultivated_area": 5.0,
        "expected_harvest_date": "2026-11-20"
    })
    assert r2.status_code == 401

    r3 = client.get("/api/matching/1")
    assert r3.status_code == 401

    r4 = client.get("/api/gis/nearby-buyers?farm_id=1")
    assert r4.status_code == 401

    r5 = client.get("/api/gis/nearby-farms?buyer_id=1")
    assert r5.status_code == 401


# --- SEC-03 Tests: Ownership checks (IDOR prevention) ---

def test_cross_user_farm_predictions_blocked(client, bob_token, db_session):
    """SEC-03: Bob cannot get or create predictions for Alice's farm."""
    alice = db_session.query(User).filter(User.email == "alice@farm.com").first()
    alice_farm = db_session.query(Farm).filter(Farm.farmer_id == alice.id).first()

    headers = {"Authorization": f"Bearer {bob_token}"}
    
    # GET predictions
    r_get = client.get(f"/api/predictions/{alice_farm.id}", headers=headers)
    assert r_get.status_code in [403, 404], f"Bob should not view Alice's prediction; got {r_get.status_code}"

    # POST prediction
    r_post = client.post("/api/predictions/biomass", json={
        "farm_id": alice_farm.id,
        "crop_id": 1,
        "cultivated_area": 5.0,
        "expected_harvest_date": "2026-11-20"
    }, headers=headers)
    assert r_post.status_code == 403, f"Bob should not trigger prediction for Alice's farm; got {r_post.status_code}"

def test_cross_user_farm_matching_blocked(client, bob_token, db_session):
    """SEC-03: Bob cannot view matches for Alice's farm."""
    alice = db_session.query(User).filter(User.email == "alice@farm.com").first()
    alice_farm = db_session.query(Farm).filter(Farm.farmer_id == alice.id).first()

    headers = {"Authorization": f"Bearer {bob_token}"}
    r = client.get(f"/api/matching/{alice_farm.id}", headers=headers)
    assert r.status_code in [403, 404], f"Bob should not match Alice's farm; got {r.status_code}"

def test_cross_user_gis_nearby_buyers_blocked(client, bob_token, db_session):
    """SEC-03: Bob cannot search nearby buyers using Alice's farm."""
    alice = db_session.query(User).filter(User.email == "alice@farm.com").first()
    alice_farm = db_session.query(Farm).filter(Farm.farmer_id == alice.id).first()

    headers = {"Authorization": f"Bearer {bob_token}"}
    r = client.get(f"/api/gis/nearby-buyers?farm_id={alice_farm.id}", headers=headers)
    assert r.status_code == 403, f"Bob should not search using Alice's farm id; got {r.status_code}"

def test_farmer_cannot_sweep_nearby_farms(client, alice_token):
    """SEC-03: Farmer cannot use nearby-farms GIS endpoint."""
    headers = {"Authorization": f"Bearer {alice_token}"}
    r = client.get("/api/gis/nearby-farms?buyer_id=1", headers=headers)
    assert r.status_code == 403, f"Farmer should not be allowed on nearby-farms; got {r.status_code}"


# --- SEC-02 Tests: Password recovery security ---

def test_forgot_password_does_not_leak_token(client):
    """SEC-02: forgot-password response must NEVER contain reset_token."""
    r = client.post("/api/auth/forgot-password", json={"email": "alice@farm.com"})
    assert r.status_code == 200
    data = r.json()
    assert "reset_token" not in data, "CRITICAL: reset_token must not be returned in API response"
    assert "message" in data

def test_forgot_password_prevents_user_enumeration(client):
    """SEC-02: forgot-password for non-existing email returns 200 with identical generic message."""
    r = client.post("/api/auth/forgot-password", json={"email": "nonexistent_random_user_999@notfound.com"})
    assert r.status_code == 200, f"Expected 200 for user enumeration prevention, got {r.status_code}"
    data = r.json()
    assert "reset_token" not in data

def test_reset_token_cannot_be_reused(client, db_session):
    """SEC-02: A password reset token cannot be reused after successful password reset."""
    alice = db_session.query(User).filter(User.email == "alice@farm.com").first()
    reset_token = create_password_reset_token("alice@farm.com", password_hash=alice.password_hash)
    
    # First reset should succeed
    r1 = client.post("/api/auth/reset-password", json={
        "token": reset_token,
        "new_password": "NewAlicePassword123!"
    })
    assert r1.status_code == 200, f"Expected 200 for first reset, got {r1.status_code}: {r1.text}"
    
    # Second reset with the exact same token must fail (400)
    r2 = client.post("/api/auth/reset-password", json={
        "token": reset_token,
        "new_password": "AnotherPassword123!"
    })
    assert r2.status_code == 400, f"Expected 400 when reusing reset token, got {r2.status_code}"
    
    # Alice can log in with new password
    login_resp = client.post("/api/auth/login", json={
        "email": "alice@farm.com",
        "password": "NewAlicePassword123!"
    })
    assert login_resp.status_code == 200


# --- SEC-01 Tests: Token type segregation ---

def test_reset_token_rejected_on_access_routes(client):
    """SEC-01: Password reset tokens cannot authenticate normal API endpoints."""
    reset_token = create_password_reset_token("alice@farm.com")
    headers = {"Authorization": f"Bearer {reset_token}"}
    r = client.get("/api/farms", headers=headers)
    assert r.status_code == 401, f"Reset token was accepted as an access token! Got {r.status_code}"


# --- SEC-05 & SEC-06 Tests: Role-separated auth and input validation ---

def test_farmer_registration_via_dedicated_endpoint(client):
    """SEC-05: Registering via /farmer/register automatically sets role to farmer."""
    resp = client.post("/api/auth/farmer/register", json={
        "name": "Kisan Dev",
        "email": "kisandev@punjabfarms.com",
        "password": "StrongPassword2026!",
        "phone": "9876543210"
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["role"] == "farmer"
    assert data["email"] == "kisandev@punjabfarms.com"

def test_buyer_registration_via_dedicated_endpoint(client):
    """SEC-05: Registering via /buyer/register automatically sets role to buyer."""
    resp = client.post("/api/auth/buyer/register", json={
        "name": "Green Energy Buyer",
        "email": "procure@greenpower.com",
        "password": "StrongPassword2026!",
        "phone": "9876543211"
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["role"] == "buyer"
    assert data["email"] == "procure@greenpower.com"

def test_role_mismatch_login_rejected(client):
    """SEC-05: Farmer credentials cannot log in at /buyer/login and vice versa."""
    # Register test farmer and buyer
    client.post("/api/auth/farmer/register", json={
        "name": "Role Test Farmer",
        "email": "roletest_farmer@farm.com",
        "password": "StrongPassword2026!",
        "phone": "9876543220"
    })
    client.post("/api/auth/buyer/register", json={
        "name": "Role Test Buyer",
        "email": "roletest_buyer@buyer.com",
        "password": "StrongPassword2026!",
        "phone": "9876543221"
    })

    # Farmer tries to log in at /buyer/login -> 401
    r1 = client.post("/api/auth/buyer/login", json={
        "email": "roletest_farmer@farm.com",
        "password": "StrongPassword2026!"
    })
    assert r1.status_code == 401, f"Farmer should be rejected at buyer login, got {r1.status_code}"
    assert "role" in r1.json()["detail"].lower() or "incorrect" in r1.json()["detail"].lower()

    # Buyer tries to log in at /farmer/login -> 401
    r2 = client.post("/api/auth/farmer/login", json={
        "email": "roletest_buyer@buyer.com",
        "password": "StrongPassword2026!"
    })
    assert r2.status_code == 401, f"Buyer should be rejected at farmer login, got {r2.status_code}"

    # Valid farmer logs in at /farmer/login -> 200
    r3 = client.post("/api/auth/farmer/login", json={
        "email": "roletest_farmer@farm.com",
        "password": "StrongPassword2026!"
    })
    assert r3.status_code == 200
    assert r3.json()["role"] == "farmer"

    # Valid buyer logs in at /buyer/login -> 200
    r4 = client.post("/api/auth/buyer/login", json={
        "email": "roletest_buyer@buyer.com",
        "password": "StrongPassword2026!"
    })
    assert r4.status_code == 200
    assert r4.json()["role"] == "buyer"

def test_password_validation_enforced(client):
    """SEC-06: Passwords < 10 chars, without letters, or without digits are rejected with 422."""
    # Too short (< 10 chars)
    r1 = client.post("/api/auth/farmer/register", json={
        "name": "Short Pwd",
        "email": "short@farm.com",
        "password": "Short1!"
    })
    assert r1.status_code == 422

    # Letters only (no digits)
    r2 = client.post("/api/auth/farmer/register", json={
        "name": "Letters Only",
        "email": "letters@farm.com",
        "password": "OnlyLettersHere!"
    })
    assert r2.status_code == 422

    # Digits only (no letters)
    r3 = client.post("/api/auth/farmer/register", json={
        "name": "Digits Only",
        "email": "digits@farm.com",
        "password": "1234567890123"
    })
    assert r3.status_code == 422

    # Invalid phone format
    r4 = client.post("/api/auth/farmer/register", json={
        "name": "Invalid Phone",
        "email": "phone@farm.com",
        "password": "ValidPassword2026!",
        "phone": "12345"
    })
    assert r4.status_code == 422

def test_legacy_auth_endpoints_still_work(client):
    """Backwards compatibility: legacy /register and /login continue working."""
    legacy_email = "legacy_farmer@farm.com"
    r_reg = client.post("/api/auth/register", json={
        "name": "Legacy Farmer",
        "email": legacy_email,
        "password": "password123",
        "role": "farmer"
    })
    assert r_reg.status_code == 201
    
    r_login = client.post("/api/auth/login", json={
        "email": legacy_email,
        "password": "password123"
    })
    assert r_login.status_code == 200
    assert r_login.json()["role"] == "farmer"

@pytest.fixture(autouse=True)
def clean_rate_limiters():
    reset_rate_limiters()
    yield
    reset_rate_limiters()

def test_auth_rate_limiting(client):
    """SEC-07: In-memory rate limiting blocks repeated failed logins and excessive forgot-password calls."""
    reset_rate_limiters()

    # 1. Test failed login rate limiting: 5 failed attempts return 401, 6th returns 429
    bad_login_payload = {
        "email": "ratelimit_user@farm.com",
        "password": "WrongPassword123!"
    }
    for attempt in range(5):
        resp = client.post("/api/auth/login", json=bad_login_payload)
        assert resp.status_code == 401, f"Attempt {attempt + 1} should be 401"

    # 6th attempt must trigger HTTP 429
    blocked_resp = client.post("/api/auth/login", json=bad_login_payload)
    assert blocked_resp.status_code == 429
    assert blocked_resp.headers.get("Retry-After") == "60"
    assert "Too many attempts" in blocked_resp.json()["detail"]

    # 2. Test forgot-password rate limiting: 3 requests succeed, 4th returns 429
    reset_rate_limiters()
    forgot_payload = {"email": "farmer@bioplan.com"}
    for attempt in range(3):
        resp = client.post("/api/auth/forgot-password", json=forgot_payload)
        assert resp.status_code == 200, f"Attempt {attempt + 1} should be 200"

    # 4th attempt must trigger HTTP 429
    blocked_forgot = client.post("/api/auth/forgot-password", json=forgot_payload)
    assert blocked_forgot.status_code == 429
    assert blocked_forgot.headers.get("Retry-After") == "60"
    assert "Too many attempts" in blocked_forgot.json()["detail"]

    # 3. Dedicated role endpoints also enforce the login rate limiter
    reset_rate_limiters()
    farmer_bad_login = {
        "email": "farmer_fail@farm.com",
        "password": "WrongPassword123!"
    }
    for attempt in range(5):
        resp = client.post("/api/auth/farmer/login", json=farmer_bad_login)
        assert resp.status_code == 401, f"Attempt {attempt + 1} should be 401"

    blocked_farmer = client.post("/api/auth/farmer/login", json=farmer_bad_login)
    assert blocked_farmer.status_code == 429
    assert blocked_farmer.headers.get("Retry-After") == "60"


# --- INT-01 Hardening Tests (P2, P3, P4, P5, P7, P8, P10) ---

def _register_and_login(client, role: str, email: str, password: str = "StrongPass2026!"):
    reg_path = f"/api/auth/{role}/register"
    login_path = f"/api/auth/{role}/login"
    r_reg = client.post(reg_path, json={
        "name": f"Test {role.title()}",
        "email": email,
        "password": password,
    })
    assert r_reg.status_code == 201, r_reg.text
    r_login = client.post(login_path, json={"email": email, "password": password})
    assert r_login.status_code == 200, r_login.text
    return r_login.json()["access_token"]


def test_p2_buyer_contact_redacted_on_demand_and_gis_but_kept_in_matching(client, db_session):
    """INT-01 / P2: Buyer contact_information is redacted for non-owners on demand and GIS endpoints, kept for owner & matching."""
    farmer_token = _register_and_login(client, "farmer", "p2_farmer@farm.com")
    farmer_headers = {"Authorization": f"Bearer {farmer_token}"}

    # Farmer creates a farm near Charlie (30.95, 75.87)
    farm_resp = client.post("/api/farms", json={
        "farm_name": "P2 Farmer Plot",
        "latitude": 30.9450,
        "longitude": 75.8650,
        "area": 5.0,
        "district": "Ludhiana",
        "state": "Punjab",
        "crops": [{
            "crop_id": 1,
            "season": "Kharif",
            "cultivated_area": 5.0,
            "expected_harvest_date": "2026-11-20",
        }],
    }, headers=farmer_headers)
    assert farm_resp.status_code == 201
    farm_id = farm_resp.json()["id"]

    charlie = db_session.query(User).filter(User.email == "charlie@buyer.com").first()
    buyer = db_session.query(Buyer).filter(Buyer.user_id == charlie.id).first()
    charlie_login = client.post("/api/auth/buyer/login", json={
        "email": "charlie@buyer.com",
        "password": "ValidPass123!",
    })
    assert charlie_login.status_code == 200
    charlie_headers = {"Authorization": f"Bearer {charlie_login.json()['access_token']}"}

    redacted_msg = "[Contact details available upon confirmed match]"

    # 1. GET /api/demand (non-owner farmer)
    r_demands = client.get("/api/demand", headers=farmer_headers)
    assert r_demands.status_code == 200
    charlie_demands = [d for d in r_demands.json() if d["buyer_id"] == buyer.id]
    assert len(charlie_demands) >= 1
    assert charlie_demands[0]["buyer"]["contact_information"] == redacted_msg

    # 2. GET /api/demand/buyer/{buyer_id} (non-owner farmer)
    r_buyer_demands = client.get(f"/api/demand/buyer/{buyer.id}", headers=farmer_headers)
    assert r_buyer_demands.status_code == 200
    assert r_buyer_demands.json()[0]["buyer"]["contact_information"] == redacted_msg

    # 3. GET /api/gis/nearby-buyers (non-owner farmer)
    r_nearby = client.get(f"/api/gis/nearby-buyers?farm_id={farm_id}&radius_km=50", headers=farmer_headers)
    assert r_nearby.status_code == 200
    charlie_nearby = [item for item in r_nearby.json() if item["buyer"]["id"] == buyer.id]
    assert len(charlie_nearby) == 1
    assert charlie_nearby[0]["buyer"]["contact_information"] == redacted_msg

    # 4. Owner still sees full contact_information on /api/demand and /api/demand/buyer/{buyer_id}
    r_owner_demands = client.get(f"/api/demand/buyer/{buyer.id}", headers=charlie_headers)
    assert r_owner_demands.status_code == 200
    assert "charlie_private@biopower.com" in r_owner_demands.json()[0]["buyer"]["contact_information"]

    # 5. Decision D-02: farm owner still receives buyer contact details in /api/matching/{farm_id}
    r_match = client.get(f"/api/matching/{farm_id}", headers=farmer_headers)
    assert r_match.status_code == 200
    matched_charlie = [m for m in r_match.json()["matches"] if m["buyer_id"] == buyer.id]
    assert len(matched_charlie) >= 1
    assert "charlie_private@biopower.com" in matched_charlie[0]["buyer"]["contact_information"]


def test_p3_buyer_blocked_from_farm_endpoints(client, charlie_token, db_session):
    """INT-01 / P3: GET /api/farms and GET /api/farms/{id} are farmer-only and owner-only."""
    alice = db_session.query(User).filter(User.email == "alice@farm.com").first()
    alice_farm = db_session.query(Farm).filter(Farm.farmer_id == alice.id).first()
    buyer_headers = {"Authorization": f"Bearer {charlie_token}"}

    r_list = client.get("/api/farms", headers=buyer_headers)
    assert r_list.status_code == 403, f"Buyer should get 403 from GET /api/farms, got {r_list.status_code}"

    r_detail = client.get(f"/api/farms/{alice_farm.id}", headers=buyer_headers)
    assert r_detail.status_code == 403, f"Buyer should get 403 from GET /api/farms/{{id}}, got {r_detail.status_code}"


def test_p4_gis_nearby_farms_profile_bound_and_radius_limited(client):
    """INT-01 / P4: nearby-farms uses only buyer's own profile (no arbitrary lat/lon) and radius_km is 1-100 on both GIS routes."""
    # Buyer with NO profile cannot query nearby-farms even if passing latitude/longitude
    no_prof_token = _register_and_login(client, "buyer", "p4_noprofile@buyer.com")
    no_prof_headers = {"Authorization": f"Bearer {no_prof_token}"}
    r_no_prof = client.get(
        "/api/gis/nearby-farms?latitude=30.9000&longitude=75.8500&radius_km=50",
        headers=no_prof_headers,
    )
    assert r_no_prof.status_code == 400, (
        f"Buyer without profile must not query arbitrary lat/lon; got {r_no_prof.status_code}"
    )

    # Buyer WITH profile at (10.0, 76.0) cannot override coordinates to find Punjab farms (~30.9, 75.85)
    prof_token = _register_and_login(client, "buyer", "p4_withprofile@buyer.com")
    prof_headers = {"Authorization": f"Bearer {prof_token}"}
    r_create = client.post("/api/buyers", json={
        "company_name": "Kerala Bio",
        "latitude": 10.0,
        "longitude": 76.0,
        "contact_information": "kerala@bio.com",
    }, headers=prof_headers)
    assert r_create.status_code == 201

    r_override = client.get(
        "/api/gis/nearby-farms?latitude=30.9000&longitude=75.8500&radius_km=50",
        headers=prof_headers,
    )
    assert r_override.status_code == 200
    assert r_override.json() == [], "Arbitrary latitude/longitude params must not override buyer profile"

    # Radius bounds (1-100) enforced on both GIS endpoints
    for bad_radius in (0, 0.5, 101, 5000):
        r_bad_farms = client.get(f"/api/gis/nearby-farms?radius_km={bad_radius}", headers=prof_headers)
        assert r_bad_farms.status_code == 422, f"Expected 422 for radius_km={bad_radius}, got {r_bad_farms.status_code}"

    farmer_token = _register_and_login(client, "farmer", "p4_farmer@farm.com")
    farmer_headers = {"Authorization": f"Bearer {farmer_token}"}
    f_resp = client.post("/api/farms", json={
        "farm_name": "P4 Farmer Plot",
        "latitude": 30.90,
        "longitude": 75.85,
        "area": 3.0,
        "district": "Ludhiana",
        "state": "Punjab",
    }, headers=farmer_headers)
    farm_id = f_resp.json()["id"]

    for bad_radius in (0, 0.5, 101, 5000):
        r_bad_buyers = client.get(
            f"/api/gis/nearby-buyers?farm_id={farm_id}&radius_km={bad_radius}",
            headers=farmer_headers,
        )
        assert r_bad_buyers.status_code == 422, f"Expected 422 for radius_km={bad_radius}, got {r_bad_buyers.status_code}"


def test_p5_login_rate_limit_ignores_spoofed_xff_unless_trusted(client, monkeypatch):
    """INT-01 / P5: Rotating X-Forwarded-For does not bypass login rate limit unless TRUST_PROXY=true."""
    reset_rate_limiters()
    monkeypatch.delenv("TRUST_PROXY", raising=False)

    for i in range(5):
        r = client.post(
            "/api/auth/login",
            json={"email": "xff_victim@farm.com", "password": "WrongPassword123!"},
            headers={"X-Forwarded-For": f"10.0.0.{i + 1}"},
        )
        assert r.status_code == 401

    r_blocked = client.post(
        "/api/auth/login",
        json={"email": "xff_victim@farm.com", "password": "WrongPassword123!"},
        headers={"X-Forwarded-For": "10.0.0.99"},
    )
    assert r_blocked.status_code == 429

    # When TRUST_PROXY=true, distinct X-Forwarded-For IPs have separate buckets
    reset_rate_limiters()
    monkeypatch.setenv("TRUST_PROXY", "true")
    for i in range(6):
        r = client.post(
            "/api/auth/login",
            json={"email": "xff_victim@farm.com", "password": "WrongPassword123!"},
            headers={"X-Forwarded-For": f"10.0.1.{i + 1}"},
        )
        assert r.status_code == 401


def test_p10_login_clear_is_per_ip_email_and_register_reset_rate_limited(client):
    """INT-01 / P10: Successful login only clears (IP, email); reset-password & register routes are rate limited."""
    reset_rate_limiters()
    _register_and_login(client, "farmer", "p10_attacker@farm.com", "StrongPass2026!")

    # 4 failed attempts on victim
    for _ in range(4):
        r = client.post("/api/auth/login", json={
            "email": "p10_victim@farm.com",
            "password": "WrongPassword123!",
        })
        assert r.status_code == 401

    # Attacker succeeds on their own account from same IP -> must NOT clear victim's count
    r_ok = client.post("/api/auth/login", json={
        "email": "p10_attacker@farm.com",
        "password": "StrongPass2026!",
    })
    assert r_ok.status_code == 200

    # 5th failure on victim -> 401, 6th -> 429
    r5 = client.post("/api/auth/login", json={
        "email": "p10_victim@farm.com",
        "password": "WrongPassword123!",
    })
    assert r5.status_code == 401
    r6 = client.post("/api/auth/login", json={
        "email": "p10_victim@farm.com",
        "password": "WrongPassword123!",
    })
    assert r6.status_code == 429

    # Reset-password rate limiting
    reset_rate_limiters()
    saw_429_reset = False
    for _ in range(10):
        r_rst = client.post("/api/auth/reset-password", json={
            "token": "invalid.reset.token",
            "new_password": "StrongNewPass2026!",
        })
        if r_rst.status_code == 429:
            saw_429_reset = True
            break
    assert saw_429_reset, "Expected POST /api/auth/reset-password to enforce rate limiting (429)"

    # Farmer & Buyer register rate limiting
    for reg_path in ("/api/auth/farmer/register", "/api/auth/buyer/register"):
        reset_rate_limiters()
        saw_429_reg = False
        for i in range(25):
            r_reg = client.post(reg_path, json={
                "name": "Rate Limit Tester",
                "email": f"rl_{reg_path.split('/')[-2]}_{i}@test.com",
                "password": "StrongPassword2026!",
            })
            if r_reg.status_code == 429:
                saw_429_reg = True
                break
        assert saw_429_reg, f"Expected {reg_path} to enforce rate limiting (429)"


def test_p7_legacy_register_and_reset_enforce_password_complexity(client, db_session):
    """INT-01 / P7: Legacy /register and /reset-password reject weak 6-char or non-complex passwords."""
    for weak_pw in ("Abc123", "onlyletters", "1234567890"):
        r_reg = client.post("/api/auth/register", json={
            "name": "Weak Pwd User",
            "email": f"weak_{weak_pw}@farm.com",
            "password": weak_pw,
            "role": "farmer",
        })
        assert r_reg.status_code == 422, f"Legacy /register accepted weak password {weak_pw!r}: {r_reg.status_code}"

    # Create a user and a valid reset token to verify schema rejects weak new_password
    _register_and_login(client, "farmer", "p7_reset@farm.com", "ValidInitial2026!")
    user = db_session.query(User).filter(User.email == "p7_reset@farm.com").first()
    reset_tok = create_password_reset_token(user.email, password_hash=user.password_hash) if "password_hash" in create_password_reset_token.__code__.co_varnames else create_password_reset_token(user.email)

    for weak_pw in ("Abc123", "onlyletters", "1234567890"):
        r_rst = client.post("/api/auth/reset-password", json={
            "token": reset_tok,
            "new_password": weak_pw,
        })
        assert r_rst.status_code == 422, f"/reset-password accepted weak password {weak_pw!r}: {r_rst.status_code}"


def test_p8_password_reset_invalidates_old_access_and_unused_reset_tokens(client, db_session):
    """INT-01 / P8: Password reset invalidates previously issued access tokens and other unused reset tokens."""
    old_access_token = _register_and_login(client, "farmer", "p8_user@farm.com", "InitialPass2026!")
    assert client.get("/api/farms", headers={"Authorization": f"Bearer {old_access_token}"}).status_code == 200

    user = db_session.query(User).filter(User.email == "p8_user@farm.com").first()
    if "password_hash" in create_password_reset_token.__code__.co_varnames:
        reset_tok_1 = create_password_reset_token(user.email, password_hash=user.password_hash)
        reset_tok_2 = create_password_reset_token(user.email, password_hash=user.password_hash)
    else:
        reset_tok_1 = create_password_reset_token(user.email)
        reset_tok_2 = create_password_reset_token(user.email)

    # Reset password using reset_tok_1
    r_reset = client.post("/api/auth/reset-password", json={
        "token": reset_tok_1,
        "new_password": "RotatedPass2026!",
    })
    assert r_reset.status_code == 200

    # Old access token must now be rejected with 401
    r_old_access = client.get("/api/farms", headers={"Authorization": f"Bearer {old_access_token}"})
    assert r_old_access.status_code == 401, (
        f"Old access token still worked after password reset! Got {r_old_access.status_code}"
    )

    # Other unused reset token must now be rejected with 400
    r_other_reset = client.post("/api/auth/reset-password", json={
        "token": reset_tok_2,
        "new_password": "AnotherPass2026!",
    })
    assert r_other_reset.status_code == 400, (
        f"Unused reset token still worked after password reset! Got {r_other_reset.status_code}"
    )
