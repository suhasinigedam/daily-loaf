import io
from datetime import date

from pypdf import PdfReader

from app.domain.statements import StatementLine, StatementTotals
from app.pdf.render import VAT_NOTE, BillData, render_bill_html, render_bill_pdf
from tests.pdf_support import requires_weasyprint


def bill(**changes) -> BillData:
    data = {
        "business_name": "Test Bakery",
        "business_address": "Teststraße 1, 60311 Frankfurt",
        "customer_name": "Asha Patil",
        "customer_address": None,
        "invoice_number": "2026-10-7",
        "issue_date": date(2026, 11, 1),
        "period_start": date(2026, 10, 1),
        "period_end": date(2026, 10, 31),
        "lines": [
            StatementLine(date(2026, 10, 5), 1, "Mini pav", 20, 40, 800),
            StatementLine(date(2026, 10, 5), 1, "Medium pav", 1, 50, 50),
        ],
        "totals": StatementTotals(0, 850, 0, 0, 850),
    }
    return BillData(**{**data, **changes})


def pdf_text(pdf: bytes) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages)


@requires_weasyprint
def test_pdf_contains_required_content():
    pdf = render_bill_pdf(bill())
    assert pdf.startswith(b"%PDF")
    text = pdf_text(pdf)
    for s in ["2026-10-7", "Asha Patil", "05.10.2026", "8,00 €", "8,50 €", VAT_NOTE]:
        assert s in text, s


def test_credit_instead_of_amount_due():
    html = render_bill_html(bill(totals=StatementTotals(0, 850, 1000, 0, -150)))
    assert "Credit" in html and "Amount due" not in html
    assert "1,50 €" in html


def test_customer_name_is_escaped():
    html = render_bill_html(bill(customer_name="<script>alert(1)</script>"))
    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html


def test_month_without_deliveries():
    html = render_bill_html(bill(lines=[], totals=StatementTotals(850, 0, 850, 0, 0)))
    assert "No deliveries this month." in html
