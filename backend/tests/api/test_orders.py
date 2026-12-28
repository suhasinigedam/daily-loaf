from datetime import date

import pytest

from app.domain.enums import OrderStatus, StatementStatus
from tests.factories import (
    make_billing_month,
    make_customer,
    make_order,
    make_statement,
    product_id,
)

URL = "/api/v1/orders"


def new_order(session, c, **kw):
    return {
        "customer_id": c.id,
        "delivery_date": "2026-11-05",
        "source": "whatsapp",
        "items": [
            {"product_id": product_id(session, "MINI_PAV"), "quantity": 20},
            {"product_id": product_id(session, "MEDIUM_PAV"), "quantity": 10},
        ],
        **kw,
    }


def test_create_order_copies_prices(client, session):
    c = make_customer(session, name="Asha")
    r = client.post(URL, json=new_order(session, c))
    assert r.status_code == 201
    o = r.json()
    assert [i["unit_price_cents"] for i in o["items"]] == [40, 55]
    assert [i["line_total_cents"] for i in o["items"]] == [800, 550]
    assert o["total_cents"] == 1350 and o["status"] == "pending"
    assert o["customer_name"] == "Asha" and o["created_by"] == "admin@example.com"

    client.post(
        "/api/v1/rates",
        json={
            "product_id": product_id(session, "MINI_PAV"),
            "price_cents": 45,
            "effective_from": "2026-11-01",
        },
    )
    # The order keeps the price it was taken at.
    assert client.get(f"{URL}/{o['id']}").json()["items"][0]["unit_price_cents"] == 40


def test_items_listed_in_product_order(client, session):
    c = make_customer(session)
    body = new_order(
        session,
        c,
        items=[
            {"product_id": product_id(session, "ROTI"), "quantity": 1},
            {"product_id": product_id(session, "MINI_PAV"), "quantity": 1},
        ],
    )
    codes = [i["product_code"] for i in client.post(URL, json=body).json()["items"]]
    assert codes == ["MINI_PAV", "ROTI"]


def test_no_rate_for_date(client, session):
    body = new_order(session, make_customer(session), delivery_date="2025-12-31")
    r = client.post(URL, json=body)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "NO_RATE_FOR_DATE"
    assert r.json()["error"]["field"] == "delivery_date"


@pytest.mark.parametrize(
    "items,field",
    [
        ([], "items"),
        ([{"product_id": "MINI_PAV", "quantity": 0}], "items.0.quantity"),
        (
            [
                {"product_id": "MINI_PAV", "quantity": 1},
                {"product_id": "MINI_PAV", "quantity": 2},
            ],
            "items",
        ),
    ],
)
def test_bad_items(client, session, items, field):
    for i in items:
        i["product_id"] = product_id(session, i["product_id"])
    r = client.post(URL, json=new_order(session, make_customer(session), items=items))
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"
    assert r.json()["error"]["field"] == field


def test_unknown_product(client, session):
    items = [{"product_id": 999999, "quantity": 1}]
    r = client.post(URL, json=new_order(session, make_customer(session), items=items))
    assert r.status_code == 422
    assert r.json()["error"]["field"] == "items.0.product_id"


def test_retired_product(client, session):
    from app.models import Product

    roti = session.get(Product, product_id(session, "ROTI"))
    roti.is_active = False
    session.flush()
    items = [{"product_id": roti.id, "quantity": 1}]
    r = client.post(URL, json=new_order(session, make_customer(session), items=items))
    assert r.status_code == 422
    assert r.json()["error"]["message"] == "Roti is no longer sold"


@pytest.mark.parametrize("action", ["deactivate", "anonymise"])
def test_inactive_customer_cannot_order(client, session, action):
    c = make_customer(session)
    client.post(f"/api/v1/customers/{c.id}/{action}")
    r = client.post(URL, json=new_order(session, c))
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "CUSTOMER_INACTIVE"


def test_unknown_customer(client, session):
    c = make_customer(session)
    r = client.post(URL, json={**new_order(session, c), "customer_id": 999999})
    assert r.json()["error"]["code"] == "NOT_FOUND"


def test_unknown_order(client):
    assert client.get(f"{URL}/999999").json()["error"]["code"] == "NOT_FOUND"


def test_status_flow(client, session):
    o = make_order(session, make_customer(session), date(2026, 11, 5), {"ROTI": 5})
    for s in ["confirmed", "in_prep", "delivered"]:
        assert client.post(f"{URL}/{o.id}/status", json={"status": s}).json()["status"] == s
    r = client.post(f"{URL}/{o.id}/status", json={"status": "cancelled"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INVALID_STATUS_TRANSITION"


def test_not_editable_in_prep(client, session):
    c = make_customer(session)
    o = make_order(session, c, date(2026, 11, 5), {"ROTI": 5}, status=OrderStatus.IN_PREP)
    r = client.put(f"{URL}/{o.id}", json=new_order(session, c))
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "ORDER_NOT_EDITABLE"


def test_edit_confirmed_recopies_price_for_new_date(client, session):
    c = make_customer(session)
    o = make_order(
        session, c, date(2026, 11, 5), {"MINI_PAV": 10, "ROTI": 2}, status=OrderStatus.CONFIRMED
    )
    client.post(
        "/api/v1/rates",
        json={
            "product_id": product_id(session, "MINI_PAV"),
            "price_cents": 45,
            "effective_from": "2026-11-20",
        },
    )
    body = new_order(
        session,
        c,
        delivery_date="2026-11-21",
        items=[
            {"product_id": product_id(session, "MINI_PAV"), "quantity": 12},
            {"product_id": product_id(session, "BROWNIE"), "quantity": 1},
        ],
    )
    r = client.put(f"{URL}/{o.id}", json=body)
    assert r.status_code == 200
    out = r.json()
    assert out["delivery_date"] == "2026-11-21"
    assert [(i["product_code"], i["quantity"], i["unit_price_cents"]) for i in out["items"]] == [
        ("MINI_PAV", 12, 45),  # updated, with the price for the new date
        ("BROWNIE", 1, 100),  # added; ROTI was removed
    ]
    assert out["total_cents"] == 640
    assert out["status"] == "confirmed"
    assert client.get(f"{URL}/{o.id}").json() == out  # saved, not just returned


@pytest.mark.parametrize("lock", ["issued_statement", "later_month_generated"])
def test_deliver_into_locked_month(client, session, lock):
    c = make_customer(session)
    o = make_order(session, c, date(2026, 10, 30), {"ROTI": 5}, status=OrderStatus.IN_PREP)
    if lock == "issued_statement":
        make_statement(session, c, date(2026, 10, 1))
    else:
        make_billing_month(session, date(2026, 11, 1))
    r = client.post(f"{URL}/{o.id}/status", json={"status": "delivered"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "PERIOD_LOCKED"
    assert r.json()["error"]["field"] == "status"
    assert client.get(f"{URL}/{o.id}").json()["status"] == "in_prep"


def test_month_stays_open_for_draft_or_other_customer(client, session):
    c, other = make_customer(session), make_customer(session, name="Other")
    o = make_order(session, c, date(2026, 10, 30), {"ROTI": 5}, status=OrderStatus.IN_PREP)
    make_statement(session, c, date(2026, 10, 1), status=StatementStatus.DRAFT)
    make_statement(session, other, date(2026, 10, 1))  # someone else's bill is issued
    make_billing_month(session, date(2026, 10, 1))  # the same month generated is not "later"
    r = client.post(f"{URL}/{o.id}/status", json={"status": "delivered"})
    assert r.json()["status"] == "delivered"


def test_cancel_allowed_in_locked_month(client, session):
    c = make_customer(session)
    o = make_order(session, c, date(2026, 10, 30), {"ROTI": 5}, status=OrderStatus.IN_PREP)
    make_statement(session, c, date(2026, 10, 1))
    r = client.post(f"{URL}/{o.id}/status", json={"status": "cancelled"})
    assert r.json()["status"] == "cancelled"


def test_list_filters(client, session):
    c, other = make_customer(session, name="Asha"), make_customer(session, name="Ravi")
    make_order(session, c, date(2026, 11, 4), {"ROTI": 1})
    wanted = make_order(session, c, date(2026, 11, 5), {"ROTI": 2})
    make_order(session, c, date(2026, 11, 5), {"ROTI": 3}, status=OrderStatus.CONFIRMED)
    make_order(session, other, date(2026, 11, 5), {"ROTI": 4})

    page = client.get(
        URL,
        params={
            "date_from": "2026-11-05",
            "date_to": "2026-11-05",
            "status": "pending",
            "customer_id": c.id,
        },
    ).json()
    assert [o["id"] for o in page["items"]] == [wanted.id]
    assert page["total"] == 1


def test_list_repeatable_status_and_order(client, session):
    c = make_customer(session)
    a = make_order(session, c, date(2026, 11, 4), {"ROTI": 1})
    b = make_order(session, c, date(2026, 11, 5), {"ROTI": 1}, status=OrderStatus.CONFIRMED)
    make_order(session, c, date(2026, 11, 6), {"ROTI": 1}, status=OrderStatus.CANCELLED)
    page = client.get(
        URL, params=[("status", "pending"), ("status", "confirmed"), ("customer_id", c.id)]
    ).json()
    assert [o["id"] for o in page["items"]] == [b.id, a.id]  # newest delivery first


def test_list_paging(client, session):
    c = make_customer(session)
    ids = [make_order(session, c, date(2026, 11, d), {"ROTI": 1}).id for d in (1, 2, 3)]
    page = client.get(URL, params={"customer_id": c.id, "limit": 1, "offset": 1}).json()
    assert [o["id"] for o in page["items"]] == [ids[1]]
    assert page["total"] == 3


def test_login_required(db_client):
    assert db_client.get(URL).status_code == 401


def test_list_query_count_does_not_grow_with_orders(client, session, engine):
    """No N+1: listing 1 order and 6 orders costs the same number of queries."""
    from sqlalchemy import event

    c = make_customer(session)

    def count_queries() -> int:
        statements: list[str] = []

        def record(conn, cursor, statement, *args):  # noqa: ANN001, ARG001
            if (
                "FROM orders" in statement
                or "FROM order_items" in statement
                or ("FROM products" in statement)
            ):
                statements.append(statement)

        event.listen(engine, "before_cursor_execute", record)
        try:
            client.get(URL, params={"customer_id": c.id})
        finally:
            event.remove(engine, "before_cursor_execute", record)
        return len(statements)

    make_order(session, c, date(2026, 11, 1), {"ROTI": 1, "MINI_PAV": 2})
    one = count_queries()
    for d in range(2, 7):
        make_order(session, c, date(2026, 11, d), {"ROTI": 1, "BROWNIE": 2})
    assert count_queries() == one
