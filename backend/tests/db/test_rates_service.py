from datetime import date

import pytest

from app.errors import DomainError, ErrorCode
from app.services.rates import add_rate, prices_on, rate_for
from tests.factories import product_id


def test_rate_for_uses_the_rate_started_by_that_day(session):
    pid = product_id(session, "MEDIUM_PAV")
    add_rate(session, pid, 58, date(2026, 11, 10), "test")

    assert rate_for(session, pid, date(2026, 11, 9)) == 55
    assert rate_for(session, pid, date(2026, 11, 10)) == 58


def test_rate_for_before_first_rate(session):
    with pytest.raises(DomainError) as err:
        rate_for(session, product_id(session, "ROTI"), date(2025, 12, 31))
    assert err.value.code is ErrorCode.NO_RATE_FOR_DATE


def test_prices_on_covers_every_active_product(session):
    prices = prices_on(session, date(2026, 6, 1))
    assert prices[product_id(session, "MINI_PAV")] == 40
    assert len(prices) == 5


def test_session_still_usable_after_duplicate(session):
    pid = product_id(session, "ROTI")
    with pytest.raises(DomainError):
        add_rate(session, pid, 110, date(2026, 1, 1), "test")
    # The savepoint undid only the failed insert, so the next one works.
    add_rate(session, pid, 120, date(2027, 1, 1), "test")
    assert rate_for(session, pid, date(2027, 1, 1)) == 120
