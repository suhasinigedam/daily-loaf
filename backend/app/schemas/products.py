"""The JSON shapes for products and their prices."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class ProductOut(BaseModel):
    """A product with its price on the requested date (None if no rate has started yet)."""

    id: int
    code: str
    name: str
    sort_order: int
    price_cents: int | None


class RateIn(BaseModel):
    """Sent by the frontend to set a new price from a date."""

    product_id: int
    price_cents: int = Field(gt=0)
    effective_from: date


class RateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    price_cents: int
    effective_from: date
