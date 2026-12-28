"""Small helpers that create or look up test data."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Customer, Product
from app.models.base import touch


def product_id(session: Session, code: str) -> int:
    """The id of a seeded product, e.g. product_id(session, "MINI_PAV")."""
    return session.scalars(select(Product.id).where(Product.code == code)).one()


def make_customer(
    session: Session, name: str = "Test Customer", is_active: bool = True
) -> Customer:
    """A customer saved in the test database (rolled back after the test)."""
    customer = Customer(name=name, is_active=is_active)
    touch(customer, "test")
    session.add(customer)
    session.flush()
    return customer
