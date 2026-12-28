from datetime import date

from app.services.period_lock import is_period_locked
from tests.factories import make_billing_month, make_customer, make_statement


def test_open_by_default(session):
    assert not is_period_locked(session, make_customer(session).id, date(2026, 10, 15))


def test_any_day_of_an_issued_month_is_locked(session):
    c = make_customer(session)
    make_statement(session, c, date(2026, 10, 1))
    assert is_period_locked(session, c.id, date(2026, 10, 31))
    assert not is_period_locked(session, c.id, date(2026, 11, 1))


def test_later_generated_month_locks_earlier_months_for_everyone(session):
    c = make_customer(session)
    make_billing_month(session, date(2026, 11, 1))
    assert is_period_locked(session, c.id, date(2026, 9, 3))
    assert not is_period_locked(session, c.id, date(2026, 11, 20))
