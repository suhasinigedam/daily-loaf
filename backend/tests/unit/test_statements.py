from dataclasses import FrozenInstanceError
from datetime import date

import pytest

from app.domain.statements import StatementLine, StatementTotals, compute_statement


def test_statement_totals() -> None:
    t = compute_statement(1000, [400, 550], [500], [-100])
    assert (t.orders_cents, t.payments_cents, t.adjustments_cents, t.closing_cents) == (
        950,
        500,
        -100,
        1350,
    )
    assert t.opening_cents == 1000


def test_credit_carries_forward() -> None:
    assert compute_statement(-200, [], [], []).closing_cents == -200


def test_overpayment_becomes_credit() -> None:
    # Owed 8,50 €, paid 10,00 € → 1,50 € credit for next month.
    assert compute_statement(0, [850], [1000], []).closing_cents == -150


def test_accepts_generators() -> None:
    # Callers will pass query results; each iterable must be read exactly once.
    t = compute_statement(0, (x for x in [100, 200]), iter([50]), iter([25]))
    assert t == StatementTotals(0, 300, 50, 25, 275)


def test_results_cannot_be_changed() -> None:
    t = compute_statement(0, [100], [], [])
    with pytest.raises(FrozenInstanceError):
        t.closing_cents = 0  # type: ignore[misc]


def test_statement_line() -> None:
    line = StatementLine(date(2026, 10, 5), 1, "Mini pav", 20, 40, 800)
    assert line.line_total_cents == line.quantity * line.unit_price_cents
