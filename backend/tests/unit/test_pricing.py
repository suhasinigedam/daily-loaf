from datetime import date

import pytest

from app.domain.pricing import resolve_rate
from app.errors import DomainError, ErrorCode

RATES = [(date(2026, 1, 1), 55), (date(2026, 11, 10), 60)]


def test_rate_before_and_on_change() -> None:
    assert resolve_rate(RATES, date(2026, 11, 9)) == 55
    assert resolve_rate(RATES, date(2026, 11, 10)) == 60


def test_order_of_rates_does_not_matter() -> None:
    assert resolve_rate(reversed(RATES), date(2026, 12, 1)) == 60


def test_no_rate_before_first() -> None:
    with pytest.raises(DomainError) as e:
        resolve_rate(RATES, date(2025, 12, 31))
    assert e.value.code == ErrorCode.NO_RATE_FOR_DATE
    assert e.value.field == "delivery_date"
    assert "31.12.2025" in e.value.message
