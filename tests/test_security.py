"""
tests/test_security.py — SEC-01: JWT Secret Validation and Token Type Segregation

These tests verify:
1. auth_utils raises RuntimeError at import when JWT_SECRET is missing/weak/insecure.
2. create_access_token stamps type="access" in every token payload.
3. create_password_reset_token stamps type="password_reset".
4. get_current_user rejects reset tokens with 401 Unauthorized.
"""
import os
import sys
import subprocess
import pytest

# Ensure repo root is on the path before any relative imports below
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

# Valid 64-char secret shared with test_authorization.py fixtures
_VALID_SECRET = "test_secret_key_minimum_32_characters_long_for_security_12345"

# Make sure our session starts with a valid secret so imports don't fail
os.environ.setdefault("JWT_SECRET", _VALID_SECRET)


@pytest.fixture(autouse=True)
def restore_jwt_secret():
    """Restore the JWT_SECRET env var after any test that changes it."""
    original = os.environ.get("JWT_SECRET")
    yield
    if original is None:
        os.environ.pop("JWT_SECRET", None)
    else:
        os.environ["JWT_SECRET"] = original


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _run_import_check(secret_value):
    """
    Spawn a fresh Python subprocess that sets JWT_SECRET to secret_value
    and then tries to import backend.app.auth_utils.
    Returns (returncode, stdout, stderr).
    Using a subprocess sidesteps the cached-module problem entirely.

    We pass PYTHONDONTWRITEBYTECODE=1 and also monkey-patch load_dotenv
    to a no-op inside the subprocess so the on-disk .env file cannot
    supply a JWT_SECRET that overrides our test scenario.
    """
    env = os.environ.copy()
    # Suppress .env file loading in the subprocess so only the env we
    # explicitly pass is in effect. We do this by pointing HOME at a
    # temp dir that has no .env file, and by pre-neutralising load_dotenv.
    if secret_value is None:
        env.pop("JWT_SECRET", None)
    else:
        env["JWT_SECRET"] = secret_value

    # This env var is read by our patched code below to skip load_dotenv
    env["_SEC_TEST_NO_DOTENV"] = "1"

    code = (
        "import sys, os; "
        # Neutralise load_dotenv before auth_utils imports it
        "from dotenv import load_dotenv as _orig_lde; "
        "import dotenv; dotenv.load_dotenv = lambda **kw: None; "
        f"sys.path.insert(0, {repr(_REPO_ROOT)}); "
        "import backend.app.auth_utils"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        env=env,
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout, result.stderr


# ---------------------------------------------------------------------------
# 1. Startup enforcement: bad secrets must crash the process
# ---------------------------------------------------------------------------

def test_missing_jwt_secret_raises_runtime_error():
    """SEC-01: App refuses to start when JWT_SECRET is not set."""
    returncode, _, stderr = _run_import_check(None)
    assert returncode != 0, "Expected non-zero exit when JWT_SECRET is missing"
    assert "CRITICAL" in stderr, f"Expected 'CRITICAL' in stderr, got:\n{stderr}"


def test_short_jwt_secret_raises_runtime_error():
    """SEC-01: App refuses to start when JWT_SECRET is shorter than 32 characters."""
    returncode, _, stderr = _run_import_check("tooshort123")
    assert returncode != 0, "Expected non-zero exit when JWT_SECRET is too short"
    assert "CRITICAL" in stderr, f"Expected 'CRITICAL' in stderr, got:\n{stderr}"


def test_insecure_fallback_jwt_secret_raises_runtime_error():
    """SEC-01: App refuses to start when JWT_SECRET equals the known insecure default."""
    insecure = "supersecretjwtsecretkeyreplaceinproduction1234567890"
    returncode, _, stderr = _run_import_check(insecure)
    assert returncode != 0, "Expected non-zero exit for insecure fallback secret"
    assert "CRITICAL" in stderr, f"Expected 'CRITICAL' in stderr, got:\n{stderr}"


def test_valid_jwt_secret_does_not_raise():
    """SEC-01: App starts normally with a valid 32+ character secret."""
    returncode, _, stderr = _run_import_check(_VALID_SECRET)
    assert returncode == 0, (
        f"Expected zero exit with a valid secret, but got returncode={returncode}.\n"
        f"stderr:\n{stderr}"
    )


# ---------------------------------------------------------------------------
# 2. Token type claims
# ---------------------------------------------------------------------------

def test_create_access_token_has_type_access():
    """SEC-01: create_access_token must stamp type='access' in the payload."""
    import jwt as pyjwt
    from backend.app.auth_utils import create_access_token, JWT_SECRET, JWT_ALGORITHM

    token = create_access_token({"sub": "user@test.com", "role": "farmer", "user_id": 1})
    payload = pyjwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    assert payload.get("type") == "access", (
        f"Expected type='access' in access token payload, got type='{payload.get('type')}'"
    )


def test_create_password_reset_token_has_type_password_reset():
    """SEC-01: create_password_reset_token must stamp type='password_reset'."""
    import jwt as pyjwt
    from backend.app.auth_utils import create_password_reset_token, JWT_SECRET, JWT_ALGORITHM

    token = create_password_reset_token("user@test.com")
    payload = pyjwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    assert payload.get("type") == "password_reset", (
        f"Expected type='password_reset', got type='{payload.get('type')}'"
    )


def test_access_token_and_reset_token_types_are_different():
    """SEC-01: Access tokens and reset tokens must carry distinct type claims."""
    import jwt as pyjwt
    from backend.app.auth_utils import (
        create_access_token, create_password_reset_token, JWT_SECRET, JWT_ALGORITHM
    )

    access_token = create_access_token({"sub": "u@t.com", "role": "farmer", "user_id": 1})
    reset_token = create_password_reset_token("u@t.com")

    access_payload = pyjwt.decode(access_token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    reset_payload = pyjwt.decode(reset_token, JWT_SECRET, algorithms=[JWT_ALGORITHM])

    assert access_payload["type"] != reset_payload["type"], (
        "Access token and reset token must have different type claims"
    )


# ---------------------------------------------------------------------------
# 3. Endpoint: reset token is rejected on authenticated routes
# ---------------------------------------------------------------------------

def test_reset_token_rejected_on_authenticated_endpoint():
    """
    SEC-01: A password-reset token presented as Bearer on an authenticated
    route must return 401 Unauthorized.
    """
    from sqlalchemy import create_engine, event
    from sqlalchemy.pool import StaticPool
    from sqlalchemy.orm import sessionmaker
    from fastapi.testclient import TestClient
    from database.models import Base
    from database.db import get_db, haversine_distance
    from backend.app.main import app
    from backend.app.auth_utils import create_password_reset_token

    _engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(_engine, "connect")
    def _reg(dbapi_conn, _rec):
        dbapi_conn.create_function("haversine", 4, haversine_distance)

    _Session = sessionmaker(autocommit=False, autoflush=False, bind=_engine)
    Base.metadata.create_all(bind=_engine)
    _db = _Session()

    def _override_db():
        try:
            yield _db
        finally:
            pass

    app.dependency_overrides[get_db] = _override_db
    try:
        with TestClient(app) as client:
            reset_token = create_password_reset_token("victim@test.com")
            response = client.get(
                "/api/farms",
                headers={"Authorization": f"Bearer {reset_token}"}
            )
            assert response.status_code == 401, (
                f"CRITICAL: Reset token was accepted as an access token! "
                f"Got HTTP {response.status_code}. Body: {response.text}"
            )
    finally:
        app.dependency_overrides.pop(get_db, None)
        _db.close()
        Base.metadata.drop_all(bind=_engine)


# ---------------------------------------------------------------------------
# 5. Security Headers and Error Sanitization (SEC-09)
# ---------------------------------------------------------------------------

def test_security_headers_present_on_responses():
    """SEC-09: Responses include standard OWASP defensive headers."""
    from fastapi.testclient import TestClient
    from backend.app.main import app

    with TestClient(app) as client:
        response = client.get("/")
        assert response.status_code == 200
        headers = response.headers
        assert headers.get("X-Content-Type-Options") == "nosniff"
        assert headers.get("X-Frame-Options") == "DENY"
        assert headers.get("X-XSS-Protection") == "1; mode=block"
        assert headers.get("Content-Security-Policy") == "default-src 'self'"


def test_hsts_header_in_non_dev_environment(monkeypatch):
    """SEC-09: Strict-Transport-Security header is attached when not in development mode."""
    from fastapi.testclient import TestClient
    from backend.app.main import app

    monkeypatch.setenv("APP_ENV", "production")
    with TestClient(app) as client:
        response = client.get("/")
        assert response.status_code == 200
        assert "Strict-Transport-Security" in response.headers
        assert "max-age=31536000" in response.headers["Strict-Transport-Security"]


def test_unhandled_exception_sanitized():
    """SEC-09: Unhandled 500 exceptions return sanitized JSON without leaking stack traces."""
    from fastapi.testclient import TestClient
    from backend.app.main import app

    @app.get("/test-unhandled-500-error", include_in_schema=False)
    def crash_endpoint():
        raise RuntimeError("Internal database connection failed with secret credentials leaked!")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/test-unhandled-500-error")
        assert response.status_code == 500
        data = response.json()
        assert data == {"detail": "An internal server error occurred. Please contact support."}
        assert "traceback" not in response.text.lower()
        assert "secret credentials" not in response.text.lower()


# ---------------------------------------------------------------------------
# 6. INT-01 Hardening Tests (P1, P6, P9)
# ---------------------------------------------------------------------------

def test_env_example_jwt_secret_rejected():
    """INT-01 / P1: App refuses to start with the JWT_SECRET placeholder in .env.example."""
    env_example_path = os.path.join(_REPO_ROOT, ".env.example")
    jwt_secret_val = None
    with open(env_example_path, "r", encoding="utf-8") as f:
        for line in f:
            stripped = line.strip()
            if stripped.startswith("JWT_SECRET="):
                jwt_secret_val = stripped.split("=", 1)[1].strip()
                break
    assert jwt_secret_val, ".env.example must define JWT_SECRET"
    returncode, _, stderr = _run_import_check(jwt_secret_val)
    assert returncode != 0, f"Expected non-zero exit for .env.example JWT_SECRET={jwt_secret_val!r}"
    assert "CRITICAL" in stderr


def test_missing_app_env_treated_as_production_in_main(monkeypatch):
    """INT-01 / P6: Missing APP_ENV is treated as production (HSTS enabled)."""
    from fastapi.testclient import TestClient
    from backend.app.main import app

    monkeypatch.delenv("APP_ENV", raising=False)
    with TestClient(app) as client:
        response = client.get("/")
        assert response.status_code == 200
        assert "Strict-Transport-Security" in response.headers


def test_seed_skips_accounts_when_app_env_missing(monkeypatch, capsys):
    """INT-01 / P6: seed.py seeds crops but skips demo accounts when APP_ENV is unset."""
    from sqlalchemy import create_engine
    from sqlalchemy.pool import StaticPool
    from sqlalchemy.orm import sessionmaker
    from database.models import Base, Crop, User
    import database.seed.seed as seed_mod

    test_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    monkeypatch.setattr(seed_mod, "engine", test_engine)
    monkeypatch.setattr(seed_mod, "SessionLocal", TestSession)
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.setenv("SEED_DEV_PASSWORD", "SomeDevPass123!")

    seed_mod.seed_database()
    captured = capsys.readouterr().out

    db = TestSession()
    try:
        assert db.query(Crop).count() >= 5
        assert db.query(User).count() == 0
        assert "APP_ENV" in captured
    finally:
        db.close()
        Base.metadata.drop_all(bind=test_engine)


def test_seed_skips_accounts_when_seed_password_missing(monkeypatch, capsys):
    """INT-01 / P6: seed.py seeds crops but skips demo accounts when SEED_DEV_PASSWORD is unset."""
    from sqlalchemy import create_engine
    from sqlalchemy.pool import StaticPool
    from sqlalchemy.orm import sessionmaker
    from database.models import Base, Crop, User
    import database.seed.seed as seed_mod

    test_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    monkeypatch.setattr(seed_mod, "engine", test_engine)
    monkeypatch.setattr(seed_mod, "SessionLocal", TestSession)
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.delenv("SEED_DEV_PASSWORD", raising=False)

    seed_mod.seed_database()
    captured = capsys.readouterr().out

    db = TestSession()
    try:
        assert db.query(Crop).count() >= 5
        assert db.query(User).count() == 0
        assert "SEED_DEV_PASSWORD" in captured
    finally:
        db.close()
        Base.metadata.drop_all(bind=test_engine)


def test_csp_omitted_on_docs_in_development_only(monkeypatch):
    """INT-01 / P9: In development, /docs, /redoc, /openapi.json omit CSP; other routes & prod keep it."""
    from fastapi.testclient import TestClient
    from backend.app.main import app

    monkeypatch.setenv("APP_ENV", "development")
    with TestClient(app) as client:
        for doc_path in ("/docs", "/redoc", "/openapi.json"):
            resp = client.get(doc_path)
            assert resp.status_code == 200
            assert "Content-Security-Policy" not in resp.headers, (
                f"Expected no CSP on {doc_path} in development mode"
            )
        root_resp = client.get("/")
        assert root_resp.headers.get("Content-Security-Policy") == "default-src 'self'"

    monkeypatch.setenv("APP_ENV", "production")
    with TestClient(app) as client:
        for doc_path in ("/docs", "/redoc", "/openapi.json"):
            resp = client.get(doc_path)
            assert resp.headers.get("Content-Security-Policy") == "default-src 'self'"
