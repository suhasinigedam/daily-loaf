from datetime import UTC, date, datetime, timedelta

import time_machine

from app.clock import today_berlin
from tests.factories import (
    make_adjustment,
    make_billing_month,
    make_customer,
    make_payment,
    make_statement,
)

PAY = "/api/v1/payments"
ADJ = "/api/v1/adjustments"


def payment(c, paid_on, amount=850, method="cash"):
    return {"customer_id": c.id, "amount_cents": amount, "paid_on": paid_on, "method": method}


# --- Payments ---


def test_record_and_list_payment(sign_in, session):
    c = make_customer(session, name="Asha")
    with time_machine.travel(datetime(2026, 11, 3, 10, tzinfo=UTC), tick=False):
        client = sign_in()
        r = client.post(PAY, json=payment(c, "2026-11-02", method="bank_transfer"))
        assert r.status_code == 201
        body = r.json()
        assert body["customer_name"] == "Asha" and body["method"] == "bank_transfer"
        assert body["created_by"] == "admin@example.com"
        listed = client.get(PAY, params={"customer_id": c.id, "month": "2026-11"}).json()
    assert [p["amount_cents"] for p in listed] == [850]


def test_future_payment_rejected(sign_in, session):
    c = make_customer(session)
    with time_machine.travel(datetime(2026, 11, 3, 10, tzinfo=UTC), tick=False):
        r = sign_in().post(PAY, json=payment(c, "2026-11-04", amount=1))
    assert r.status_code == 422
    assert r.json()["error"]["field"] == "paid_on"


def test_today_means_today_in_berlin(sign_in, session):
    c = make_customer(session)
    # 23:30 UTC on 3 Nov is already 4 Nov in Berlin: a payment on 4 Nov is not "future".
    with time_machine.travel(datetime(2026, 11, 3, 23, 30, tzinfo=UTC), tick=False):
        r = sign_in().post(PAY, json=payment(c, "2026-11-04"))
    assert r.status_code == 201


def test_inactive_customer_can_still_pay(client, session):
    c = make_customer(session, is_active=False)
    r = client.post(PAY, json=payment(c, today_berlin().isoformat()))
    assert r.status_code == 201


def test_unknown_customer(client):
    body = {"customer_id": 999999, "amount_cents": 100, "paid_on": "2026-11-01", "method": "cash"}
    r = client.post(PAY, json=body)
    assert r.json()["error"]["code"] == "NOT_FOUND"


def test_amount_must_be_positive(client, session):
    r = client.post(PAY, json=payment(make_customer(session), "2026-11-01", amount=0))
    assert r.status_code == 422 and r.json()["error"]["field"] == "amount_cents"


def test_payment_in_locked_month(client, session):
    c = make_customer(session)
    make_statement(session, c, date(2026, 10, 1))
    r = client.post(PAY, json=payment(c, "2026-10-15", amount=100))
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "PERIOD_LOCKED"
    assert r.json()["error"]["field"] == "paid_on"


def test_delete_payment(client, session):
    c = make_customer(session)
    p = make_payment(session, c, 500, date(2026, 11, 2))
    assert client.delete(f"{PAY}/{p.id}").status_code == 204
    assert client.get(PAY, params={"customer_id": c.id}).json() == []
    assert client.delete(f"{PAY}/{p.id}").json()["error"]["code"] == "NOT_FOUND"


def test_delete_payment_in_locked_month(client, session):
    c = make_customer(session)
    p = make_payment(session, c, 500, date(2026, 10, 15))
    make_billing_month(session, date(2026, 11, 1))  # a later month was generated
    r = client.delete(f"{PAY}/{p.id}")
    assert r.status_code == 409 and r.json()["error"]["code"] == "PERIOD_LOCKED"
    assert [x["id"] for x in client.get(PAY, params={"customer_id": c.id}).json()] == [p.id]


def test_list_filters_by_month_and_customer(client, session):
    c, other = make_customer(session), make_customer(session, name="Other")
    make_payment(session, c, 100, date(2026, 10, 31))
    newest = make_payment(session, c, 300, date(2026, 11, 30))
    oldest = make_payment(session, c, 200, date(2026, 11, 1))
    make_payment(session, other, 400, date(2026, 11, 5))
    listed = client.get(PAY, params={"customer_id": c.id, "month": "2026-11"}).json()
    assert [p["id"] for p in listed] == [newest.id, oldest.id]


def test_bad_month_param(client):
    r = client.get(PAY, params={"month": "2026-13"})
    assert r.status_code == 422 and r.json()["error"]["field"] == "month"


# --- Adjustments ---


def test_adjustment_create_and_lock(client, session):
    c = make_customer(session)
    make_statement(session, c, date(2026, 10, 1))

    r = client.post(
        ADJ,
        json={
            "customer_id": c.id,
            "amount_cents": -100,
            "applies_to_month": "2026-12",
            "reason": "Two rotis were burnt",
        },
    )
    assert r.status_code == 201
    assert r.json()["applies_to_month"] == "2026-12" and r.json()["amount_cents"] == -100

    r = client.post(
        ADJ,
        json={
            "customer_id": c.id,
            "amount_cents": -100,
            "applies_to_month": "2026-10",
            "reason": "Too late",
        },
    )
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "PERIOD_LOCKED"
    assert r.json()["error"]["field"] == "applies_to_month"

    listed = client.get(ADJ, params={"customer_id": c.id, "month": "2026-12"}).json()
    assert [(a["amount_cents"], a["reason"]) for a in listed] == [(-100, "Two rotis were burnt")]


def test_adjustment_zero_rejected(client, session):
    r = client.post(
        ADJ,
        json={
            "customer_id": make_customer(session).id,
            "amount_cents": 0,
            "applies_to_month": "2026-12",
            "reason": "Nothing",
        },
    )
    assert r.status_code == 422 and r.json()["error"]["field"] == "amount_cents"


def test_adjustment_bad_month_and_reason(client, session):
    c = make_customer(session)
    base = {
        "customer_id": c.id,
        "amount_cents": 50,
        "applies_to_month": "2026-12",
        "reason": "Extra delivery fee",
    }
    r = client.post(ADJ, json={**base, "applies_to_month": "2026-13"})
    assert r.json()["error"]["field"] == "applies_to_month"
    r = client.post(ADJ, json={**base, "reason": "  x "})
    assert r.json()["error"]["field"] == "reason"


def test_delete_adjustment_respects_lock(client, session):
    c = make_customer(session)
    open_one = make_adjustment(session, c, 50, date(2026, 12, 1))
    locked = make_adjustment(session, c, 50, date(2026, 10, 1))
    make_statement(session, c, date(2026, 10, 1))
    assert client.delete(f"{ADJ}/{open_one.id}").status_code == 204
    r = client.delete(f"{ADJ}/{locked.id}")
    assert r.status_code == 409 and r.json()["error"]["code"] == "PERIOD_LOCKED"
    assert client.delete(f"{ADJ}/999999").json()["error"]["code"] == "NOT_FOUND"


def test_login_required(db_client):
    assert db_client.get(PAY).status_code == 401
    assert db_client.get(ADJ).status_code == 401


def test_today_is_allowed(client, session):
    today = today_berlin()
    assert (
        client.post(PAY, json=payment(make_customer(session), today.isoformat())).status_code == 201
    )
    tomorrow = (today + timedelta(days=1)).isoformat()
    assert client.post(PAY, json=payment(make_customer(session), tomorrow)).status_code == 422
