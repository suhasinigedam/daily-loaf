"""Money in (payments) and manual corrections (adjustments) for a customer's balance."""

from datetime import date

from sqlalchemy import CheckConstraint, ForeignKey, Identity, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.enums import PaymentMethod
from app.models.base import AuditMixin, Base, pg_enum


class Payment(AuditMixin, Base):
    __tablename__ = "payments"
    __table_args__ = (CheckConstraint("amount_cents > 0", name="amount_positive"),)

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    amount_cents: Mapped[int]
    paid_on: Mapped[date]
    method: Mapped[PaymentMethod] = mapped_column(pg_enum(PaymentMethod, "payment_method"))
    note: Mapped[str | None] = mapped_column(Text)


class Adjustment(AuditMixin, Base):
    """A correction: positive adds to what the customer owes, negative is a credit."""

    __tablename__ = "adjustments"
    __table_args__ = (
        CheckConstraint("amount_cents <> 0", name="amount_not_zero"),
        CheckConstraint("extract(day from applies_to_month) = 1", name="month_first_day"),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    amount_cents: Mapped[int]
    applies_to_month: Mapped[date]
    reason: Mapped[str] = mapped_column(Text)
