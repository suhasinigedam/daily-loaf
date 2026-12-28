import pytest

from app.errors import DomainError, ErrorCode
from app.services.customers import get_active_customer
from tests.factories import make_customer


def test_get_active_customer_returns_active(session):
    c = make_customer(session)
    assert get_active_customer(session, c.id) is c


def test_get_active_customer_refuses_inactive(session):
    c = make_customer(session, is_active=False)
    with pytest.raises(DomainError) as err:
        get_active_customer(session, c.id)
    assert err.value.code is ErrorCode.CUSTOMER_INACTIVE


def test_get_active_customer_unknown(session):
    with pytest.raises(DomainError) as err:
        get_active_customer(session, 999999)
    assert err.value.code is ErrorCode.NOT_FOUND
