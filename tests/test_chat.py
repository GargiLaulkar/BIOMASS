import os
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ["JWT_SECRET"] = os.environ.get("JWT_SECRET") or "test_secret_key_minimum_32_characters_long_for_security_12345"

from backend.app.api import chat as chat_api
from backend.app.main import app
from backend.app.auth_utils import create_access_token
from backend.app.services.chat import ChatNotConfiguredError, ChatServiceError
from database.db import get_db
from database.models import Base, User


@pytest.fixture()
def client():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = session_factory()
    user = User(name="Chat User", email="chat@example.com", password_hash="not-used", role="farmer")
    db.add(user)
    db.commit()
    db.refresh(user)

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    chat_api.reset_chat_rate_limiter()
    with TestClient(app) as test_client:
        yield test_client, user
    app.dependency_overrides.clear()
    db.close()
    Base.metadata.drop_all(bind=engine)


def auth_headers(user):
    token = create_access_token(
        {"sub": user.email, "role": user.role, "user_id": user.id},
        password_hash=user.password_hash,
    )
    return {"Authorization": f"Bearer {token}"}


def test_chat_returns_mocked_gemini_response(client, monkeypatch):
    test_client, user = client
    monkeypatch.setattr(chat_api, "generate_response", lambda message, history: "General guidance: retain dry residue safely.")
    response = test_client.post(
        "/api/chat",
        headers=auth_headers(user),
        json={"message": "How should I store rice straw?", "history": [{"role": "user", "content": "I grow rice."}]},
    )
    assert response.status_code == 200
    assert response.json() == {"response": "General guidance: retain dry residue safely."}


@pytest.mark.parametrize("payload", [{"message": ""}, {"message": "   "}, {"message": "x" * 2001}])
def test_chat_rejects_invalid_messages(client, payload):
    test_client, user = client
    response = test_client.post("/api/chat", headers=auth_headers(user), json=payload)
    assert response.status_code == 422


def test_chat_requires_authentication(client):
    test_client, _ = client
    response = test_client.post("/api/chat", json={"message": "When is rabi season?"})
    assert response.status_code == 401


def test_chat_reports_missing_api_key(client, monkeypatch):
    test_client, user = client
    monkeypatch.setattr(chat_api, "generate_response", lambda *_: (_ for _ in ()).throw(ChatNotConfiguredError()))
    response = test_client.post("/api/chat", headers=auth_headers(user), json={"message": "When is rabi season?"})
    assert response.status_code == 503
    assert response.json()["detail"] == "Chat is not configured. Please contact support."


def test_chat_hides_provider_failures(client, monkeypatch):
    test_client, user = client
    monkeypatch.setattr(chat_api, "generate_response", lambda *_: (_ for _ in ()).throw(ChatServiceError("private detail")))
    response = test_client.post("/api/chat", headers=auth_headers(user), json={"message": "When is rabi season?"})
    assert response.status_code == 502
    assert response.json()["detail"] == "Chat is temporarily unavailable. Please try again later."
