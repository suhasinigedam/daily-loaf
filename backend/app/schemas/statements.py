"""The JSON shapes for monthly statements."""

import re
from datetime import date, datetime

from pydantic import BaseModel, field_validator

from app.domain.enums import StatementStatus

_MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


class GenerateIn(BaseModel):
    month: str

    @field_validator("month")
    @classmethod
    def month_format(cls, value: str) -> str:
        if not _MONTH.match(value):
            raise ValueError("Month must look like 2026-10")
        return value


class StatementOut(BaseModel):
    id: int
    customer_id: int
    customer_name: str
    customer_phone: str | None
    month: str
    invoice_number: str
    opening_cents: int
    orders_cents: int
    payments_cents: int
    adjustments_cents: int
    closing_cents: int
    status: StatementStatus
    issued_at: datetime | None
    has_pdf: bool


class StatementLineOut(BaseModel):
    delivery_date: date
    order_id: int
    product_name: str
    quantity: int
    unit_price_cents: int
    line_total_cents: int


class StatementDetail(StatementOut):
    lines: list[StatementLineOut]


class PdfLink(BaseModel):
    url: str
