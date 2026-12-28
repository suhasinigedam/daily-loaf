"""The JSON shapes for payments and adjustments."""

import re
from datetime import date

from pydantic import BaseModel, Field, field_validator

from app.clock import today_berlin
from app.domain.enums import PaymentMethod

_MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


class PaymentIn(BaseModel):
    customer_id: int
    amount_cents: int = Field(gt=0)
    paid_on: date
    method: PaymentMethod
    note: str | None = Field(default=None, max_length=500)

    @field_validator("paid_on")
    @classmethod
    def not_in_future(cls, value: date) -> date:
        # "Today" is today in Berlin, not on the server's clock (Lambda runs in UTC).
        if value > today_berlin():
            raise ValueError("A payment can't be in the future")
        return value


class PaymentOut(BaseModel):
    id: int
    customer_id: int
    customer_name: str
    amount_cents: int
    paid_on: date
    method: PaymentMethod
    note: str | None
    created_by: str


class AdjustmentIn(BaseModel):
    customer_id: int
    amount_cents: int
    applies_to_month: str = Field(description='"YYYY-MM"')
    reason: str

    @field_validator("amount_cents")
    @classmethod
    def not_zero(cls, value: int) -> int:
        if value == 0:
            raise ValueError("An adjustment can't be 0")
        return value

    @field_validator("applies_to_month")
    @classmethod
    def month_format(cls, value: str) -> str:
        if not _MONTH.match(value):
            raise ValueError("Month must look like 2026-10")
        return value

    @field_validator("reason")
    @classmethod
    def reason_length(cls, value: str) -> str:
        value = value.strip()
        if not 3 <= len(value) <= 500:
            raise ValueError("Give a reason of 3 to 500 characters")
        return value


class AdjustmentOut(BaseModel):
    id: int
    customer_id: int
    customer_name: str
    amount_cents: int
    applies_to_month: str
    reason: str
    created_by: str
