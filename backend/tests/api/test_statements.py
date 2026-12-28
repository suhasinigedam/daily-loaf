from datetime import date

from sqlalchemy import update

from app.domain.enums import OrderStatus, StatementStatus
from app.models import MonthlyStatement
from app.services.statements import outstanding_total
from tests.factories import (
    make_adjustment,
    make_customer,
    make_order,
    make_payment,
)

GEN = "/api/v1/statements/generate"


def setup_october(session):
    a, b = make_customer(session, name="A"), make_customer(session, name="B")
    make_order(
        session,
        a,
        date(2026, 10, 5),
        {"MINI_PAV": 20, "MEDIUM_PAV": 10},
        status=OrderStatus.DELIVERED,
    )  # 1350
    make_order(session, a, date(2026, 10, 6), {"ROTI": 5}, status=OrderStatus.CANCELLED)
    make_order(session, a, date(2026, 10, 7), {"ROTI": 5}, status=OrderStatus.PENDING)
    make_payment(session, a, 500, date(2026, 10, 20))
    return a, b


def issue_all(session):
    session.execute(update(MonthlyStatement).values(status=StatementStatus.ISSUED))


def totals(s):
    return (
        s["opening_cents"],
        s["orders_cents"],
        s["payments_cents"],
        s["adjustments_cents"],
        s["closing_cents"],
    )


def test_generate_first_month(client, session):
    a, _ = setup_october(session)
    st = client.post(GEN, json={"month": "2026-10"}).json()
    assert len(st) == 1  # B has no activity → no statement
    s = st[0]
    # Only the delivered order counts; cancelled and pending ones don't.
    assert totals(s) == (0, 1350, 500, 0, 850)
    assert s["status"] == "draft" and s["invoice_number"] == f"2026-10-{a.id}"
    assert s["customer_name"] == "A" and s["has_pdf"] is False


def test_next_month_needs_previous_issued(client, session):
    setup_october(session)
    client.post(GEN, json={"month": "2026-10"})
    r = client.post(GEN, json={"month": "2026-11"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "PREVIOUS_MONTH_NOT_ISSUED"


def test_months_cannot_be_skipped(client, session):
    setup_october(session)
    client.post(GEN, json={"month": "2026-10"})
    issue_all(session)
    r = client.post(GEN, json={"month": "2026-12"})  # November was never generated
    assert r.json()["error"]["code"] == "PREVIOUS_MONTH_NOT_ISSUED"


def test_carry_forward(client, session):
    a, _ = setup_october(session)
    client.post(GEN, json={"month": "2026-10"})
    issue_all(session)
    make_order(session, a, date(2026, 11, 3), {"NORMAL_PAV": 10}, status=OrderStatus.DELIVERED)
    make_payment(session, a, 850, date(2026, 11, 4))
    s = client.post(GEN, json={"month": "2026-11"}).json()[0]
    assert (s["opening_cents"], s["closing_cents"]) == (850, 600)
    make_order(session, a, date(2026, 12, 1), {"ROTI": 2}, status=OrderStatus.DELIVERED)
    # 600 billed in November + 200 delivered in December, not yet billed.
    assert client.get(f"/api/v1/customers/{a.id}").json()["balance_cents"] == 800


def test_credit_carries_and_zero_balance_skipped(client, session):
    a, b = setup_october(session)
    make_order(session, b, date(2026, 10, 9), {"ROTI": 1}, status=OrderStatus.DELIVERED)
    make_payment(session, b, 100, date(2026, 10, 10))  # B ends October at exactly 0
    make_payment(session, a, 1000, date(2026, 10, 21))  # A pays too much: 850 - 1000 = -150
    october = {s["customer_name"]: s for s in client.post(GEN, json={"month": "2026-10"}).json()}
    assert october["A"]["closing_cents"] == -150
    assert october["B"]["closing_cents"] == 0
    issue_all(session)

    november = client.post(GEN, json={"month": "2026-11"}).json()
    # B: closing 0 and nothing in November → no bill. A: the credit carries over.
    assert [(s["customer_name"], s["opening_cents"], s["closing_cents"]) for s in november] == [
        ("A", -150, -150)
    ]


def test_adjustments_count(client, session):
    a, _ = setup_october(session)
    make_adjustment(session, a, -100, date(2026, 10, 1), "Burnt rotis")
    s = client.post(GEN, json={"month": "2026-10"}).json()[0]
    assert (s["adjustments_cents"], s["closing_cents"]) == (-100, 750)


def test_regenerate_replaces_drafts(client, session):
    a, _ = setup_october(session)
    client.post(GEN, json={"month": "2026-10"})
    make_order(session, a, date(2026, 10, 30), {"ROTI": 1}, status=OrderStatus.DELIVERED)
    st = client.post(GEN, json={"month": "2026-10"}).json()
    assert len(st) == 1
    assert st[0]["orders_cents"] == 1450


def test_regenerate_keeps_issued_bills(client, session):
    a, b = setup_october(session)
    client.post(GEN, json={"month": "2026-10"})
    issue_all(session)
    make_order(session, b, date(2026, 10, 30), {"ROTI": 1}, status=OrderStatus.DELIVERED)
    st = {s["customer_name"]: s for s in client.post(GEN, json={"month": "2026-10"}).json()}
    assert st["A"]["status"] == "issued" and st["A"]["closing_cents"] == 850  # untouched
    assert st["B"]["status"] == "draft" and st["B"]["closing_cents"] == 100


def test_regenerate_after_later_month_rejected(client, session):
    setup_october(session)
    client.post(GEN, json={"month": "2026-10"})
    issue_all(session)
    client.post(GEN, json={"month": "2026-11"})
    r = client.post(GEN, json={"month": "2026-10"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "LATER_MONTH_GENERATED"


def test_future_month_rejected(client, session):
    setup_october(session)
    r = client.post(GEN, json={"month": "2099-01"})
    assert r.status_code == 422 and r.json()["error"]["field"] == "month"
    # Nothing was generated, so October is still open for deliveries.
    assert client.post(GEN, json={"month": "2026-10"}).status_code == 200


def test_bad_month(client):
    r = client.post(GEN, json={"month": "2026-13"})
    assert r.status_code == 422 and r.json()["error"]["field"] == "month"
    r = client.get("/api/v1/statements", params={"month": "Oct"})
    assert r.status_code == 422 and r.json()["error"]["field"] == "month"


def test_detail_lines(client, session):
    a, _ = setup_october(session)
    make_order(session, a, date(2026, 10, 2), {"ROTI": 1}, status=OrderStatus.DELIVERED)
    sid = client.post(GEN, json={"month": "2026-10"}).json()[0]["id"]
    s = client.get(f"/api/v1/statements/{sid}").json()
    assert [
        (
            line["delivery_date"],
            line["product_name"],
            line["quantity"],
            line["unit_price_cents"],
            line["line_total_cents"],
        )
        for line in s["lines"]
    ] == [
        ("2026-10-02", "Roti", 1, 100, 100),
        ("2026-10-05", "Mini pav", 20, 40, 800),
        ("2026-10-05", "Medium pav", 10, 55, 550),
    ]
    assert sum(line["line_total_cents"] for line in s["lines"]) == s["orders_cents"]


def test_list_filters(client, session):
    a, _ = setup_october(session)
    client.post(GEN, json={"month": "2026-10"})
    assert len(client.get("/api/v1/statements", params={"month": "2026-10"}).json()) == 1
    assert client.get("/api/v1/statements", params={"customer_id": a.id}).json()[0]["month"] == (
        "2026-10"
    )
    assert client.get("/api/v1/statements", params={"month": "2026-09"}).json() == []
    assert client.get("/api/v1/statements/999999").json()["error"]["code"] == "NOT_FOUND"


def test_balance_without_any_generated_month(client, session):
    a, b = setup_october(session)
    make_payment(session, b, 300, date(2026, 10, 1))
    assert client.get(f"/api/v1/customers/{a.id}").json()["balance_cents"] == 850
    assert client.get(f"/api/v1/customers/{b.id}").json()["balance_cents"] == -300
    assert outstanding_total(session) == 850  # B's credit doesn't reduce what A owes


def test_generate_query_count_does_not_grow_with_customers(client, session, engine):
    """One grouped query per kind of money, not one per customer."""
    from sqlalchemy import event

    def count(month: str) -> int:
        n = 0

        def record(*args):  # noqa: ANN002
            nonlocal n
            n += 1

        event.listen(engine, "before_cursor_execute", record)
        try:
            client.post(GEN, json={"month": month})
        finally:
            event.remove(engine, "before_cursor_execute", record)
        return n

    c = make_customer(session)
    make_order(session, c, date(2026, 10, 5), {"ROTI": 1}, status=OrderStatus.DELIVERED)
    one = count("2026-10")
    for i in range(5):
        c = make_customer(session, name=f"C{i}")
        make_order(session, c, date(2026, 10, 5), {"ROTI": 1}, status=OrderStatus.DELIVERED)
        make_payment(session, c, 50, date(2026, 10, 6))
    assert count("2026-10") <= one + 1  # bulk insert of statements may batch differently


def test_login_required(db_client):
    assert db_client.get("/api/v1/statements").status_code == 401
