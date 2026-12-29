"""Database queries for the dashboard. No business rules here, only SQL."""

from collections.abc import Collection, Sequence
from datetime import date

from sqlalchemy import Row, func, select
from sqlalchemy.orm import Session

from app.domain.enums import OrderStatus
from app.models import Order, OrderItem, Product


def status_counts(session: Session, day: date) -> dict[OrderStatus, int]:
    """{status: number of orders} for one delivery date; statuses without orders are missing."""
    stmt = (
        select(Order.status, func.count()).where(Order.delivery_date == day).group_by(Order.status)
    )
    return {status: count for status, count in session.execute(stmt)}


def quantities(
    session: Session, day: date, statuses: Collection[OrderStatus]
) -> Sequence[Row[str, str, int]]:
    """(code, name, total quantity) per product for one day's orders, in menu order."""
    total = func.sum(OrderItem.quantity)
    stmt = (
        select(Product.code, Product.name, total)
        .join(OrderItem, OrderItem.product_id == Product.id)
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.delivery_date == day, Order.status.in_(statuses))
        .group_by(Product.id, Product.code, Product.name, Product.sort_order)
        .having(total > 0)
        .order_by(Product.sort_order, Product.id)
    )
    return session.execute(stmt).all()
