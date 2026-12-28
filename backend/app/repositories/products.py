"""Database queries for products and rates. No business rules here, only reading and writing."""

from collections.abc import Sequence
from datetime import date

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.models import Product, ProductRate


def active_products(session: Session) -> Sequence[Product]:
    stmt = select(Product).where(Product.is_active).order_by(Product.sort_order)
    return session.scalars(stmt).all()


def current_prices(session: Session, on: date) -> dict[int, int]:
    """{product_id: price_cents} for every product that has a rate started by `on`.

    DISTINCT ON keeps the first row per product; ordering by effective_from DESC makes that
    the newest rate on or before the date. One query for all products.
    """
    stmt = (
        select(ProductRate.product_id, ProductRate.price_cents)
        .where(ProductRate.effective_from <= on)
        .ext(distinct_on(ProductRate.product_id))
        .order_by(ProductRate.product_id, ProductRate.effective_from.desc())
    )
    return {product_id: price for product_id, price in session.execute(stmt)}


def rate_pairs(session: Session, product_id: int) -> list[tuple[date, int]]:
    """(effective_from, price_cents) for one product, for resolve_rate."""
    stmt = select(ProductRate.effective_from, ProductRate.price_cents).where(
        ProductRate.product_id == product_id
    )
    return [(d, price) for d, price in session.execute(stmt)]


def rates_newest_first(session: Session, product_id: int) -> Sequence[ProductRate]:
    stmt = (
        select(ProductRate)
        .where(ProductRate.product_id == product_id)
        .order_by(ProductRate.effective_from.desc())
    )
    return session.scalars(stmt).all()
