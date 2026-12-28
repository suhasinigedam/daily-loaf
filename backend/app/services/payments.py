"""Payments (money in) and adjustments (corrections), both guarded by the billing lock."""

from collections.abc import Sequence
from datetime import date

from sqlalchemy import Row
from sqlalchemy.orm import Session

from app.clock import parse_month
from app.errors import DomainError, ErrorCode
from app.models import Adjustment, Customer, Payment
from app.models.base import touch
from app.repositories import payments as repo
from app.schemas.payments import AdjustmentIn, PaymentIn
from app.services.customers import get_customer
from app.services.period_lock import assert_period_open


def _month(month: str | None) -> date | None:
    return parse_month(month) if month else None


# --- Payments ---


def list_payments(
    session: Session, customer_id: int | None, month: str | None
) -> Sequence[Row[Payment, str]]:
    return repo.payments(session, customer_id, _month(month))


def record_payment(session: Session, data: PaymentIn, username: str) -> tuple[Payment, Customer]:
    # Inactive customers may still pay what they owe, so only existence is checked.
    customer = get_customer(session, data.customer_id)
    assert_period_open(session, customer.id, data.paid_on, "paid_on")
    payment = Payment(**data.model_dump())
    touch(payment, username)
    session.add(payment)
    session.flush()
    return payment, customer


def delete_payment(session: Session, payment_id: int) -> None:
    payment = session.get(Payment, payment_id)
    if payment is None:
        raise DomainError(ErrorCode.NOT_FOUND, "Payment not found", field="payment_id")
    assert_period_open(session, payment.customer_id, payment.paid_on, "paid_on")
    session.delete(payment)
    session.flush()


# --- Adjustments ---


def list_adjustments(
    session: Session, customer_id: int | None, month: str | None
) -> Sequence[Row[Adjustment, str]]:
    return repo.adjustments(session, customer_id, _month(month))


def add_adjustment(
    session: Session, data: AdjustmentIn, username: str
) -> tuple[Adjustment, Customer]:
    customer = get_customer(session, data.customer_id)
    month = parse_month(data.applies_to_month)
    assert_period_open(session, customer.id, month, "applies_to_month")
    adjustment = Adjustment(
        customer_id=customer.id,
        amount_cents=data.amount_cents,
        applies_to_month=month,
        reason=data.reason,
    )
    touch(adjustment, username)
    session.add(adjustment)
    session.flush()
    return adjustment, customer


def delete_adjustment(session: Session, adjustment_id: int) -> None:
    adjustment = session.get(Adjustment, adjustment_id)
    if adjustment is None:
        raise DomainError(ErrorCode.NOT_FOUND, "Adjustment not found", field="adjustment_id")
    assert_period_open(
        session, adjustment.customer_id, adjustment.applies_to_month, "applies_to_month"
    )
    session.delete(adjustment)
    session.flush()
