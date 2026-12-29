"""The JSON shape of the dashboard: one response for the morning screen."""

from datetime import date

from pydantic import BaseModel

from app.domain.enums import OrderStatus


class BakingTotal(BaseModel):
    product_code: str
    product_name: str
    quantity: int


class DashboardOut(BaseModel):
    date: date
    orders_by_status: dict[OrderStatus, int]
    baking_totals: list[BakingTotal]
    outstanding_cents: int
