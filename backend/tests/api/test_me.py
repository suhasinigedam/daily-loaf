import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.main import create_app


@pytest.fixture
def dev_client(test_settings: Settings) -> TestClient:
    settings = test_settings.model_copy(update={"auth_mode": "dev"})
    return TestClient(create_app(settings))


def test_me_requires_a_token(dev_client: TestClient) -> None:
    r = dev_client.get("/api/v1/me")
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "UNAUTHORIZED"


def test_me_returns_username_for_dev_token(dev_client: TestClient) -> None:
    r = dev_client.get("/api/v1/me", headers={"Authorization": "Bearer dev:asha@example.com"})
    assert r.status_code == 200
    assert r.json() == {"username": "asha@example.com"}


def test_dev_token_rejected_outside_dev_mode(anon_client: TestClient) -> None:
    r = anon_client.get("/api/v1/me", headers={"Authorization": "Bearer dev:asha@example.com"})
    assert r.status_code == 401


def test_dev_mode_not_allowed_outside_local() -> None:
    with pytest.raises(ValidationError):
        Settings(
            environment="prod",
            auth_mode="dev",
            database_url="postgresql+psycopg://unused",
            bills_bucket="b",
            business_name="x",
            business_address="y",
        )
