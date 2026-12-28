"""The JSON shapes for customers: what the API accepts and what it returns."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _clean_name(value: str | None) -> str:
    # Explicit null is refused too: a customer always needs a name.
    value = (value or "").strip()
    if not value:
        raise ValueError("Name is required")
    return value


class CustomerIn(BaseModel):
    """Sent by the frontend to create a customer."""

    name: str = Field(max_length=200)
    phone: str | None = Field(default=None, max_length=50)
    address: str | None = None
    notes: str | None = None

    _name = field_validator("name")(_clean_name)


class CustomerPatch(BaseModel):
    """Sent to change a customer. Only the fields present in the JSON are changed."""

    name: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=50)
    address: str | None = None
    notes: str | None = None

    _name = field_validator("name")(_clean_name)


class CustomerOut(BaseModel):
    """Returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    phone: str | None
    address: str | None
    notes: str | None
    is_active: bool
    anonymised_at: datetime | None
    created_at: datetime
    created_by: str


class CustomerDetail(CustomerOut):
    """One customer, with what they owe right now (negative is a credit)."""

    balance_cents: int
