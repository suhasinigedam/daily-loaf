import io
from datetime import UTC, date, datetime

import time_machine
from pypdf import PdfReader

from app.domain.enums import OrderStatus
from tests.api.test_statements import setup_october
from tests.factories import make_order
from tests.pdf_support import requires_weasyprint

# Issuing renders a PDF, so every test here needs WeasyPrint.
pytestmark = requires_weasyprint

BEFORE_MONTH_END = datetime(2026, 10, 31, 21, 0, tzinfo=UTC)  # 22:00 Berlin, 31 Oct
AFTER_MONTH_END = datetime(2026, 10, 31, 23, 30, tzinfo=UTC)  # 00:30 Berlin, 1 Nov


def draft_october(client, session) -> int:
    setup_october(session)
    return client.post("/api/v1/statements/generate", json={"month": "2026-10"}).json()[0]["id"]


def test_issue_before_month_end_rejected(sign_in, session):
    with time_machine.travel(BEFORE_MONTH_END, tick=False):
        client = sign_in()
        sid = draft_october(client, session)
        r = client.post(f"/api/v1/statements/{sid}/issue")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "MONTH_NOT_ENDED"


def test_issue_locks_and_stores_pdf(sign_in, session, bill_store):
    with time_machine.travel(AFTER_MONTH_END, tick=False):
        client = sign_in()
        sid = draft_october(client, session)
        s = client.post(f"/api/v1/statements/{sid}/issue").json()
        assert s["status"] == "issued" and s["has_pdf"] is True and s["issued_at"]

        key = f"statements/2026-10/{s['customer_id']}.pdf"
        head = bill_store.client.head_object(Bucket="test-bills", Key=key)
        assert head["ContentType"] == "application/pdf"
        assert head["ServerSideEncryption"] == "AES256"

        r = client.post(f"/api/v1/statements/{sid}/issue")
        assert r.json()["error"]["code"] == "STATEMENT_ALREADY_ISSUED"

        r = client.post(
            "/api/v1/payments",
            json={
                "customer_id": s["customer_id"],
                "amount_cents": 100,
                "paid_on": "2026-10-15",
                "method": "cash",
            },
        )
        assert r.json()["error"]["code"] == "PERIOD_LOCKED"

        url = client.get(f"/api/v1/statements/{sid}/pdf").json()["url"]
    assert key in url and "X-Amz-Expires=300" in url


def test_pdf_file_download(sign_in, db_client, session):
    with time_machine.travel(AFTER_MONTH_END, tick=False):
        client = sign_in()
        sid = draft_october(client, session)
        s = client.post(f"/api/v1/statements/{sid}/issue").json()
        r = client.get(f"/api/v1/statements/{sid}/pdf/file")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF")
    assert r.headers["content-disposition"] == (
        f'attachment; filename="daily-loaf-bill-2026-10-{s["customer_id"]}.pdf"'
    )
    assert r.headers["cache-control"] == "no-store"

    del db_client.headers["Authorization"]
    assert db_client.get(f"/api/v1/statements/{sid}/pdf/file").status_code == 401


def test_pdf_of_draft_rejected(client, session):
    sid = draft_october(client, session)
    for path in ("pdf", "pdf/file"):
        r = client.get(f"/api/v1/statements/{sid}/{path}")
        assert r.status_code == 409
        assert r.json()["error"]["code"] == "STATEMENT_NOT_ISSUED"
    assert client.get("/api/v1/statements/999999/pdf").json()["error"]["code"] == "NOT_FOUND"
    assert client.post("/api/v1/statements/999999/issue").json()["error"]["code"] == "NOT_FOUND"


def test_issue_includes_late_delivery(sign_in, session):
    """A delivery after the drafts were made is in the totals and on the PDF."""
    with time_machine.travel(AFTER_MONTH_END, tick=False):
        client = sign_in()
        sid = draft_october(client, session)
        customer_id = client.get(f"/api/v1/statements/{sid}").json()["customer_id"]
        from app.models import Customer

        customer = session.get(Customer, customer_id)
        make_order(session, customer, date(2026, 10, 30), {"ROTI": 2}, status=OrderStatus.DELIVERED)
        s = client.post(f"/api/v1/statements/{sid}/issue").json()
        pdf = client.get(f"/api/v1/statements/{sid}/pdf/file").content
    assert (s["orders_cents"], s["closing_cents"]) == (1550, 1050)
    text = "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages)
    assert "30.10.2026" in text and "10,50 €" in text
