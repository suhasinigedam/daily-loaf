"""Monthly statement maths. Pure Python: no database. All amounts are whole cents.

    closing = opening + orders - payments + adjustments

A positive closing balance is what the customer owes; a negative one is a credit. Either way
it becomes next month's opening balance (carry-forward).
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class StatementTotals:
    opening_cents: int
    orders_cents: int
    payments_cents: int
    adjustments_cents: int
    closing_cents: int


@dataclass(frozen=True)
class StatementLine:
    """One row on the bill: a product delivered on a date."""

    delivery_date: date
    order_id: int
    product_name: str
    quantity: int
    unit_price_cents: int
    line_total_cents: int


def compute_statement(
    opening_cents: int,
    order_line_totals: Iterable[int],
    payments: Iterable[int],
    adjustments: Iterable[int],
) -> StatementTotals:
    """Add up one customer's month. `payments` are positive amounts received."""
    orders_cents = sum(order_line_totals)
    payments_cents = sum(payments)
    adjustments_cents = sum(adjustments)
    return StatementTotals(
        opening_cents=opening_cents,
        orders_cents=orders_cents,
        payments_cents=payments_cents,
        adjustments_cents=adjustments_cents,
        closing_cents=opening_cents + orders_cents - payments_cents + adjustments_cents,
    )
