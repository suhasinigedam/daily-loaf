from datetime import UTC, date, datetime

import time_machine

from app.domain.enums import OrderStatus
from tests.factories import make_customer, make_order, make_payment

URL = "/api/v1/dashboard"


def test_dashboard_uses_berlin_today(sign_in, session):
    c = make_customer(session)
    d = date(2026, 11, 4)
    make_order(session, c, d, {"MINI_PAV": 20}, status=OrderStatus.CONFIRMED)
    make_order(session, c, d, {"MINI_PAV": 10, "ROTI": 5})
    make_order(session, c, d, {"MINI_PAV": 99}, status=OrderStatus.CANCELLED)
    make_order(session, c, date(2026, 11, 3), {"MINI_PAV": 7})
    # 23:30 UTC on 3 November is already 00:30 on 4 November in Berlin.
    with time_machine.travel(datetime(2026, 11, 3, 23, 30, tzinfo=UTC), tick=False):
        body = sign_in().get(URL).json()
    assert body["date"] == "2026-11-04"
    assert [(t["product_code"], t["quantity"]) for t in body["baking_totals"]] == [
        ("MINI_PAV", 30),
        ("ROTI", 5),
    ]
    assert body["orders_by_status"] == {
        "pending": 1,
        "confirmed": 1,
        "in_prep": 0,
        "delivered": 0,
        "cancelled": 1,
    }


def test_in_prep_is_baked_and_delivered_is_not(sign_in, session):
    c = make_customer(session)
    d = date(2026, 11, 4)
    make_order(session, c, d, {"ROTI": 4}, status=OrderStatus.IN_PREP)
    make_order(session, c, d, {"ROTI": 50}, status=OrderStatus.DELIVERED)
    with time_machine.travel(datetime(2026, 11, 4, 8, tzinfo=UTC), tick=False):
        body = sign_in().get(URL).json()
    assert [(t["product_code"], t["quantity"]) for t in body["baking_totals"]] == [("ROTI", 4)]
    assert body["orders_by_status"]["in_prep"] == 1
    assert body["orders_by_status"]["delivered"] == 1


def test_empty_day(sign_in, session):
    with time_machine.travel(datetime(2026, 11, 4, 8, tzinfo=UTC), tick=False):
        body = sign_in().get(URL).json()
    assert body["baking_totals"] == []
    assert set(body["orders_by_status"].values()) == {0}
    assert body["outstanding_cents"] == 0


def test_outstanding_ignores_credit(client, session):
    a, b = make_customer(session, name="A"), make_customer(session, name="B")
    make_order(session, a, date(2026, 10, 5), {"MINI_PAV": 20}, status=OrderStatus.DELIVERED)
    make_payment(session, b, 300, date(2026, 10, 6))
    owed = client.get(f"/api/v1/customers/{a.id}").json()["balance_cents"]
    assert owed > 0
    # B's credit of 300 doesn't reduce what A owes.
    assert client.get(URL).json()["outstanding_cents"] == owed


def test_login_required(db_client):
    assert db_client.get(URL).status_code == 401
