"""Database queries for payments and adjustments. No business rules here, only SQL."""

from collections.abc import Sequence
from datetime import date

from sqlalchemy import Row, select
from sqlalchemy.orm import Session

from app.clock import next_month
from app.models import Adjustment, Customer, Payment


def payments(
    session: Session, customer_id: int | None, month: date | None
) -> Sequence[Row[Payment, str]]:
    """(payment, customer name) rows, newest first."""
    stmt = select(Payment, Customer.name).join(Customer, Customer.id == Payment.customer_id)
    if customer_id is not None:
        stmt = stmt.where(Payment.customer_id == customer_id)
    if month is not None:
        stmt = stmt.where(Payment.paid_on >= month, Payment.paid_on < next_month(month))
    return session.execute(stmt.order_by(Payment.paid_on.desc(), Payment.id.desc())).all()


def adjustments(
    session: Session, customer_id: int | None, month: date | None
) -> Sequence[Row[Adjustment, str]]:
    """(adjustment, customer name) rows, newest month first."""
    stmt = select(Adjustment, Customer.name).join(Customer, Customer.id == Adjustment.customer_id)
    if customer_id is not None:
        stmt = stmt.where(Adjustment.customer_id == customer_id)
    if month is not None:
        stmt = stmt.where(Adjustment.applies_to_month == month)
    return session.execute(
        stmt.order_by(Adjustment.applies_to_month.desc(), Adjustment.id.desc())
    ).all()
