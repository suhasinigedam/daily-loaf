"""Customer rules: never deleted, only deactivated or anonymised, so old bills stay intact."""

from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.errors import DomainError, ErrorCode
from app.models import Customer
from app.models.base import touch
from app.repositories import customers as repo
from app.schemas.customers import CustomerIn, CustomerPatch
from app.search.sync import mark_dirty


def get_customer(session: Session, customer_id: int) -> Customer:
    customer = session.get(Customer, customer_id)
    if customer is None:
        raise DomainError(ErrorCode.NOT_FOUND, "Customer not found", field="customer_id")
    return customer


def get_active_customer(session: Session, customer_id: int) -> Customer:
    """For new orders (BE-7): the customer must exist and be active."""
    customer = get_customer(session, customer_id)
    if not customer.is_active:
        raise DomainError(
            ErrorCode.CUSTOMER_INACTIVE, "This customer is inactive", field="customer_id"
        )
    return customer


def _refuse_if_anonymised(customer: Customer) -> None:
    if customer.anonymised_at is not None:
        raise DomainError(
            ErrorCode.CUSTOMER_INACTIVE, "This customer's data was deleted and can't be changed"
        )


def search(
    session: Session, q: str, include_inactive: bool, limit: int, offset: int
) -> tuple[Sequence[Customer], int]:
    return repo.search(session, q.strip(), include_inactive, limit, offset)


def create(session: Session, data: CustomerIn, username: str) -> Customer:
    customer = Customer(**data.model_dump())
    touch(customer, username)
    session.add(customer)
    session.flush()
    mark_dirty(session, "customer", customer.id)
    return customer


def update(session: Session, customer_id: int, data: CustomerPatch, username: str) -> Customer:
    customer = get_customer(session, customer_id)
    _refuse_if_anonymised(customer)
    # exclude_unset: a field left out of the JSON is left alone; "phone": null clears it.
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(customer, field, value)
    touch(customer, username)
    session.flush()
    mark_dirty(session, "customer", customer.id)
    return customer


def set_active(session: Session, customer_id: int, active: bool, username: str) -> Customer:
    customer = get_customer(session, customer_id)
    if active:
        _refuse_if_anonymised(customer)
    customer.is_active = active
    touch(customer, username)
    session.flush()
    mark_dirty(session, "customer", customer.id)
    return customer


def anonymise(session: Session, customer_id: int, username: str) -> Customer:
    """GDPR erasure: wipe personal data but keep the row, so past bills still add up."""
    customer = get_customer(session, customer_id)
    if customer.anonymised_at is not None:
        return customer  # already done; doing it twice changes nothing
    customer.name = f"Anonymised customer #{customer.id}"
    customer.phone = None
    customer.address = None
    customer.notes = None
    customer.is_active = False
    customer.anonymised_at = datetime.now(UTC)
    touch(customer, username)
    session.flush()
    mark_dirty(session, "customer", customer.id)
    return customer
