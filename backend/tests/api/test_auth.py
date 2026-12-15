from collections.abc import Callable

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import User
from app.tokens import create_access_token

PASSWORD = "correct-horse-battery-staple"


def login(client: TestClient, email: str, password: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    return {"status": r.status_code, "body": r.json()}


# ---------- POST /auth/login ----------


def test_login_returns_token_for_correct_password(
    db_client: TestClient, make_user: Callable[..., User], test_settings: Settings
) -> None:
    make_user("asha@example.com", PASSWORD)
    result = login(db_client, "Asha@Example.com", PASSWORD)  # different case on purpose
    assert result["status"] == 200
    assert result["body"]["token_type"] == "bearer"
    payload = jwt.decode(
        result["body"]["access_token"], test_settings.jwt_secret, algorithms=["HS256"]
    )
    assert payload["sub"] == "asha@example.com"


@pytest.mark.parametrize(
    ("email", "password"),
    [("asha@example.com", "wrong-password"), ("nobody@example.com", PASSWORD)],
)
def test_wrong_password_and_unknown_email_look_the_same(
    db_client: TestClient, make_user: Callable[..., User], email: str, password: str
) -> None:
    make_user("asha@example.com", PASSWORD)
    result = login(db_client, email, password)
    assert result["status"] == 401
    assert result["body"]["error"]["message"] == "Incorrect email or password"


def test_inactive_user_cannot_log_in(db_client: TestClient, make_user: Callable[..., User]) -> None:
    make_user("asha@example.com", PASSWORD, is_active=False)
    assert login(db_client, "asha@example.com", PASSWORD)["status"] == 401


# ---------- GET /me ----------


def test_me_with_login_token(db_client: TestClient, make_user: Callable[..., User]) -> None:
    make_user("asha@example.com", PASSWORD)
    token = login(db_client, "asha@example.com", PASSWORD)["body"]["access_token"]
    r = db_client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.json() == {"username": "asha@example.com"}


def test_me_without_token(db_client: TestClient) -> None:
    r = db_client.get("/api/v1/me")
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "UNAUTHORIZED"


def test_me_with_tampered_token(db_client: TestClient, make_user: Callable[..., User]) -> None:
    make_user("asha@example.com", PASSWORD)
    token = login(db_client, "asha@example.com", PASSWORD)["body"]["access_token"]
    tampered = token[:-2] + ("A" if token[-2] != "A" else "B") + token[-1]
    r = db_client.get("/api/v1/me", headers={"Authorization": f"Bearer {tampered}"})
    assert r.status_code == 401


def test_me_with_expired_token(
    db_client: TestClient, make_user: Callable[..., User], test_settings: Settings
) -> None:
    make_user("asha@example.com", PASSWORD)
    expired = create_access_token("asha@example.com", test_settings.jwt_secret, expires_minutes=-1)
    r = db_client.get("/api/v1/me", headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401


def test_me_refused_after_user_is_deactivated(
    db_client: TestClient, make_user: Callable[..., User], session: Session
) -> None:
    user = make_user("asha@example.com", PASSWORD)
    token = login(db_client, "asha@example.com", PASSWORD)["body"]["access_token"]
    user.is_active = False
    session.flush()
    r = db_client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


# ---------- Security rules ----------


def test_password_is_stored_hashed(make_user: Callable[..., User]) -> None:
    user = make_user("asha@example.com", PASSWORD)
    assert PASSWORD not in user.password_hash
    assert user.password_hash.startswith("$argon2")


def test_short_jwt_secret_is_refused() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            database_url="postgresql+psycopg://unused",
            bills_bucket="b",
            business_name="x",
            business_address="y",
            jwt_secret="too-short",
        )
