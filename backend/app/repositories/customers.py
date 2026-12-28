"""Database queries for customers. No business rules here, only SQL."""

from collections.abc import Sequence

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.models import Customer


def _escape_like(text: str) -> str:
    """So a search for "50%" looks for the characters 50%, not "50 then anything"."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _filtered(q: str, include_inactive: bool) -> Select[Customer]:
    stmt = select(Customer)
    if not include_inactive:
        stmt = stmt.where(Customer.is_active)
    if q:
        pattern = f"%{_escape_like(q)}%"
        stmt = stmt.where(
            or_(
                Customer.name.ilike(pattern, escape="\\"),
                Customer.phone.ilike(pattern, escape="\\"),
            )
        )
    return stmt


def search(
    session: Session, q: str, include_inactive: bool, limit: int, offset: int
) -> tuple[Sequence[Customer], int]:
    """One page of matching customers, ordered by name, and the total number that match."""
    stmt = _filtered(q, include_inactive)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    # id as a tie-breaker keeps pages stable when two customers share a name.
    rows = session.scalars(stmt.order_by(Customer.name, Customer.id).limit(limit).offset(offset))
    return rows.all(), total
