"""The billing-period lock: once a month is billed, its deliveries and money can't change.

Month M is locked for customer C if C has an issued statement for M, or if any later month
has already been generated (its opening balances were built from M's closing balances).
"""

from datetime import date

from sqlalchemy import exists, or_, select
from sqlalchemy.orm import Session

from app.clock import month_start
from app.domain.enums import StatementStatus
from app.errors import DomainError, ErrorCode
from app.models import BillingMonth, MonthlyStatement


def is_period_locked(session: Session, customer_id: int, month: date) -> bool:
    m = month_start(month)
    issued = exists().where(
        MonthlyStatement.customer_id == customer_id,
        MonthlyStatement.month == m,
        MonthlyStatement.status == StatementStatus.ISSUED,
    )
    later_generated = exists().where(BillingMonth.month > m)
    return bool(session.scalar(select(or_(issued, later_generated))))


def assert_period_open(session: Session, customer_id: int, on: date, field: str) -> None:
    if is_period_locked(session, customer_id, on):
        raise DomainError(
            ErrorCode.PERIOD_LOCKED,
            f"{on:%m/%Y} is already billed for this customer",
            field=field,
        )
