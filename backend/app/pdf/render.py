"""Bills as PDF: a Jinja2 HTML template, turned into A4 by WeasyPrint.

No external fonts or images, so rendering needs no network (it runs inside Lambda).
"""

from dataclasses import dataclass
from datetime import date
from itertools import groupby

from jinja2 import Environment, PackageLoader, select_autoescape

from app.domain.statements import StatementLine, StatementTotals
from app.money import format_eur

# Required on every bill from a small business that charges no VAT.
VAT_NOTE = "Gemäß § 19 UStG wird keine Umsatzsteuer berechnet."


@dataclass(frozen=True)
class BillData:
    business_name: str
    business_address: str
    customer_name: str
    customer_address: str | None
    invoice_number: str
    issue_date: date
    period_start: date
    period_end: date
    lines: list[StatementLine]
    totals: StatementTotals


def _de_date(d: date) -> str:
    return d.strftime("%d.%m.%Y")


# autoescape: a customer called "<script>" is printed as text, never run as HTML.
_env = Environment(
    loader=PackageLoader("app.pdf", "templates"),
    autoescape=select_autoescape(["html"]),
)
_env.filters["eur"] = format_eur
_env.filters["de_date"] = _de_date


def render_bill_html(data: BillData) -> str:
    days = [(day, list(lines)) for day, lines in groupby(data.lines, key=lambda x: x.delivery_date)]
    return _env.get_template("bill.html").render(bill=data, days=days, vat_note=VAT_NOTE)


def render_bill_pdf(data: BillData) -> bytes:
    # Imported here, not at the top: WeasyPrint needs system libraries (Pango), and the rest
    # of the API should still start on a machine without them.
    from weasyprint import HTML

    pdf: bytes = HTML(string=render_bill_html(data)).write_pdf()
    return pdf
