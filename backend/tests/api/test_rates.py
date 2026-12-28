from collections.abc import Callable
from datetime import UTC, datetime

import time_machine
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import User
from tests.factories import product_id


def test_default_date_is_today_in_berlin(
    db_client: TestClient, make_user: Callable[..., User], session: Session
) -> None:
    make_user("admin@example.com", "test-password-123")
    pid = product_id(session, "MINI_PAV")
    # Sign in inside the time travel: a token issued "later" would look like it's from the future.
    # 23:30 UTC on 9 Nov is already 10 Nov in Berlin, so the new price must apply.
    with time_machine.travel(datetime(2026, 11, 9, 23, 30, tzinfo=UTC), tick=False):
        r = db_client.post(
            "/api/v1/auth/login",
            json={"email": "admin@example.com", "password": "test-password-123"},
        )
        headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
        db_client.post(
            "/api/v1/rates",
            json={"product_id": pid, "price_cents": 45, "effective_from": "2026-11-10"},
            headers=headers,
        )
        products = db_client.get("/api/v1/products", headers=headers).json()
    assert [(p["code"], p["price_cents"]) for p in products] == [
        ("MINI_PAV", 45),
        ("MEDIUM_PAV", 55),
        ("NORMAL_PAV", 60),
        ("BROWNIE", 100),
        ("ROTI", 100),
    ]


def test_new_rate_applies_from_its_date(client: TestClient, session: Session) -> None:
    pid = product_id(session, "MEDIUM_PAV")
    r = client.post(
        "/api/v1/rates",
        json={"product_id": pid, "price_cents": 58, "effective_from": "2026-11-10"},
    )
    assert r.status_code == 201
    assert r.json()["price_cents"] == 58

    def price(d: str) -> int | None:
        products = client.get(f"/api/v1/products?on={d}").json()
        return next(p["price_cents"] for p in products if p["code"] == "MEDIUM_PAV")

    assert price("2026-11-09") == 55
    assert price("2026-11-10") == 58


def test_rate_history_newest_first(client: TestClient, session: Session) -> None:
    pid = product_id(session, "ROTI")
    client.post(
        "/api/v1/rates",
        json={"product_id": pid, "price_cents": 110, "effective_from": "2026-12-01"},
    )
    rates = client.get(f"/api/v1/products/{pid}/rates").json()
    assert [(r["price_cents"], r["effective_from"]) for r in rates] == [
        (110, "2026-12-01"),
        (100, "2026-01-01"),
    ]


def test_duplicate_rate_date(client: TestClient, session: Session) -> None:
    body = {
        "product_id": product_id(session, "ROTI"),
        "price_cents": 110,
        "effective_from": "2026-01-01",
    }
    r = client.post("/api/v1/rates", json=body)
    assert r.status_code == 409
    assert r.json()["error"] == {
        "code": "RATE_EXISTS",
        "message": "A price already starts on this date",
        "field": "effective_from",
    }


def test_price_must_be_positive(client: TestClient, session: Session) -> None:
    r = client.post(
        "/api/v1/rates",
        json={
            "product_id": product_id(session, "ROTI"),
            "price_cents": 0,
            "effective_from": "2026-12-01",
        },
    )
    assert r.status_code == 422
    assert r.json()["error"]["field"] == "price_cents"


def test_price_is_null_before_first_rate(client: TestClient) -> None:
    products = client.get("/api/v1/products?on=2025-12-31").json()
    assert len(products) == 5
    assert all(p["price_cents"] is None for p in products)


def test_unknown_product(client: TestClient) -> None:
    r = client.post(
        "/api/v1/rates",
        json={"product_id": 999999, "price_cents": 50, "effective_from": "2026-12-01"},
    )
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"
    assert client.get("/api/v1/products/999999/rates").json()["error"]["code"] == "NOT_FOUND"


def test_login_required(db_client: TestClient) -> None:
    assert db_client.get("/api/v1/products").status_code == 401
    assert db_client.get("/api/v1/products/1/rates").status_code == 401
    r = db_client.post(
        "/api/v1/rates", json={"product_id": 1, "price_cents": 50, "effective_from": "2026-12-01"}
    )
    assert r.status_code == 401
