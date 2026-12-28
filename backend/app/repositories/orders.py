"""Database queries for orders. No business rules here, only SQL."""

from collections.abc import Collection, Sequence
from datetime import date

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.domain.enums import OrderStatus
from app.models import Order, OrderItem, Product


def _with_details(stmt: Select[Order]) -> Select[Order]:
    # Without these, showing 50 orders would run 1 query for the orders, then 1 per order for
    # its items, then 1 per item for its product: the "N+1" problem. selectinload fetches all
    # items (and then all their products) in one extra query each.
    return stmt.options(
        joinedload(Order.customer),
        selectinload(Order.items).selectinload(OrderItem.product),
    )


def get(session: Session, order_id: int) -> Order | None:
    return session.scalars(_with_details(select(Order).where(Order.id == order_id))).first()


def search(
    session: Session,
    *,
    date_from: date | None,
    date_to: date | None,
    statuses: Collection[OrderStatus],
    customer_id: int | None,
    limit: int,
    offset: int,
) -> tuple[Sequence[Order], int]:
    stmt = select(Order)
    if date_from:
        stmt = stmt.where(Order.delivery_date >= date_from)
    if date_to:
        stmt = stmt.where(Order.delivery_date <= date_to)
    if statuses:
        stmt = stmt.where(Order.status.in_(statuses))
    if customer_id is not None:
        stmt = stmt.where(Order.customer_id == customer_id)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    page = stmt.order_by(Order.delivery_date.desc(), Order.id.desc()).limit(limit).offset(offset)
    return session.scalars(_with_details(page)).all(), total


def products_by_id(session: Session, ids: Collection[int]) -> dict[int, Product]:
    return {p.id: p for p in session.scalars(select(Product).where(Product.id.in_(ids)))}
