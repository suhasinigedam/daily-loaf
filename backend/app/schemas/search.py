"""The JSON shapes of search: one query, hits of two kinds, counts for the filters."""

import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.domain.enums import OrderStatus

DocKind = Literal["customer", "order"]

_MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


class SearchQuery(BaseModel):
    q: str = Field(default="", max_length=200)
    kind: DocKind | None = None
    status: OrderStatus | None = None
    month: str | None = Field(default=None, description='"YYYY-MM"')
    limit: int = Field(default=20, ge=1, le=50)

    @field_validator("q")
    @classmethod
    def strip(cls, value: str) -> str:
        return value.strip()

    @field_validator("month")
    @classmethod
    def month_format(cls, value: str | None) -> str | None:
        if value is not None and not _MONTH.match(value):
            raise ValueError("Month must look like 2026-10")
        return value

    @property
    def orders_only(self) -> bool:
        """Status and month exist only on orders, so filtering by them leaves out customers."""
        return self.kind == "order" or self.status is not None or self.month is not None


class SearchHit(BaseModel):
    kind: DocKind
    id: int
    title: str
    subtitle: str | None
    delivery_date: date | None = None
    status: OrderStatus | None = None
    total_cents: int | None = None
    highlight: str | None = None


class ProductTotal(BaseModel):
    product_code: str
    product_name: str
    quantity: int


class Facets(BaseModel):
    kind: dict[str, int]
    status: dict[str, int]
    month: dict[str, int]


class SearchResult(BaseModel):
    total: int
    hits: list[SearchHit]
    facets: Facets
    # Only the matching orders, in menu order.
    product_totals: list[ProductTotal]
