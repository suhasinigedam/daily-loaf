"""The JSON shapes for orders."""

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator

from app.domain.enums import OrderSource, OrderStatus


class OrderItemIn(BaseModel):
    product_id: int
    quantity: int = Field(ge=1)


class OrderIn(BaseModel):
    """A whole order. Used to create one, and to replace one with PUT."""

    customer_id: int
    delivery_date: date
    source: OrderSource = OrderSource.WHATSAPP
    notes: str | None = None
    items: list[OrderItemIn] = Field(min_length=1)

    @field_validator("items")
    @classmethod
    def one_line_per_product(cls, items: list[OrderItemIn]) -> list[OrderItemIn]:
        ids = [i.product_id for i in items]
        if len(ids) != len(set(ids)):
            raise ValueError("Each product can appear only once; change its quantity instead")
        return items


class OrderItemOut(BaseModel):
    product_id: int
    product_code: str
    product_name: str
    quantity: int
    unit_price_cents: int
    line_total_cents: int


class OrderOut(BaseModel):
    id: int
    customer_id: int
    customer_name: str
    delivery_date: date
    source: OrderSource
    status: OrderStatus
    notes: str | None
    items: list[OrderItemOut]
    total_cents: int
    created_at: datetime
    created_by: str


class StatusChange(BaseModel):
    status: OrderStatus
