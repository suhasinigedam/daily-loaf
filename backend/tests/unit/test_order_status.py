import pytest

from app.domain.enums import OrderStatus
from app.domain.order_status import ALLOWED, check_transition, is_editable
from app.errors import DomainError, ErrorCode

ALLOWED_PAIRS = [
    ("pending", "confirmed"),
    ("confirmed", "in_prep"),
    ("in_prep", "delivered"),
    ("pending", "cancelled"),
    ("confirmed", "cancelled"),
    ("in_prep", "cancelled"),
]


@pytest.mark.parametrize(("a", "b"), ALLOWED_PAIRS)
def test_allowed_transitions(a: str, b: str) -> None:
    check_transition(OrderStatus(a), OrderStatus(b))


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("delivered", "cancelled"),
        ("pending", "in_prep"),
        ("cancelled", "pending"),
        ("pending", "delivered"),
        ("delivered", "pending"),
        ("pending", "pending"),
    ],
)
def test_rejected_transitions(a: str, b: str) -> None:
    with pytest.raises(DomainError) as e:
        check_transition(OrderStatus(a), OrderStatus(b))
    assert e.value.code == ErrorCode.INVALID_STATUS_TRANSITION
    assert e.value.field == "status"


def test_every_other_pair_is_rejected() -> None:
    # Checks all 25 combinations, so a transition added by mistake can't slip through.
    allowed = {(OrderStatus(a), OrderStatus(b)) for a, b in ALLOWED_PAIRS}
    for a in OrderStatus:
        for b in OrderStatus:
            if (a, b) in allowed:
                continue
            with pytest.raises(DomainError):
                check_transition(a, b)


def test_delivered_and_cancelled_are_final() -> None:
    assert ALLOWED[OrderStatus.DELIVERED] == frozenset()
    assert ALLOWED[OrderStatus.CANCELLED] == frozenset()


def test_editable_only_before_prep() -> None:
    assert [s for s in OrderStatus if is_editable(s)] == [
        OrderStatus.PENDING,
        OrderStatus.CONFIRMED,
    ]
