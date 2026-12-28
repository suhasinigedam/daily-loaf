"""The order life cycle as a small state machine. Pure Python: no database.

    pending → confirmed → in_prep → delivered
       ↓          ↓          ↓
       └──────────┴──────────┴──→ cancelled

delivered and cancelled are final: nothing leaves them.
"""

from app.domain.enums import OrderStatus
from app.errors import DomainError, ErrorCode

ALLOWED: dict[OrderStatus, frozenset[OrderStatus]] = {
    OrderStatus.PENDING: frozenset({OrderStatus.CONFIRMED, OrderStatus.CANCELLED}),
    OrderStatus.CONFIRMED: frozenset({OrderStatus.IN_PREP, OrderStatus.CANCELLED}),
    OrderStatus.IN_PREP: frozenset({OrderStatus.DELIVERED, OrderStatus.CANCELLED}),
    OrderStatus.DELIVERED: frozenset(),
    OrderStatus.CANCELLED: frozenset(),
}

# Items (products and quantities) can change only before baking starts.
_EDITABLE = frozenset({OrderStatus.PENDING, OrderStatus.CONFIRMED})


def check_transition(current: OrderStatus, target: OrderStatus) -> None:
    """Raise INVALID_STATUS_TRANSITION unless `current → target` is an allowed step."""
    if target not in ALLOWED[current]:
        raise DomainError(
            ErrorCode.INVALID_STATUS_TRANSITION,
            f"An order can't move from {current} to {target}",
            field="status",
        )


def is_editable(status: OrderStatus) -> bool:
    return status in _EDITABLE
