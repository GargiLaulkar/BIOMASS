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
    return create_access_token({"sub": alice.email, "role": alice.role, "user_id": alice.id, "type": "access"})

@pytest.fixture(scope="module")
def bob_token(db_session):
    bob = db_session.query(User).filter(User.email == "bob@farm.com").first()
    return create_access_token({"sub": bob.email, "role": bob.role, "user_id": bob.id, "type": "access"})

@pytest.fixture(scope="module")
def charlie_token(db_session):
    charlie = db_session.query(User).filter(User.email == "charlie@buyer.com").first()
    return create_access_token({"sub": charlie.email, "role": charlie.role, "user_id": charlie.id, "type": "access"})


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

def test_reset_token_cannot_be_reused(client):
    """SEC-02: A password reset token cannot be reused after successful password reset."""
    reset_token = create_password_reset_token("alice@farm.com")
    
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
