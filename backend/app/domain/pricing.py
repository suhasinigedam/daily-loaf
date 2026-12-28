"""Which price applies on a date. Pure Python: no database, so it is easy to test."""

from collections.abc import Iterable
from datetime import date

from app.errors import DomainError, ErrorCode


def resolve_rate(rates: Iterable[tuple[date, int]], on: date) -> int:
    """Return the price of the newest rate that started on or before `on`.

    `rates` are (effective_from, price_cents) pairs, in any order.
    """
    started = [(effective_from, price) for effective_from, price in rates if effective_from <= on]
    if not started:
        raise DomainError(
            ErrorCode.NO_RATE_FOR_DATE,
            f"No price set for {on:%d.%m.%Y}",
            field="delivery_date",
        )
    return max(started)[1]
