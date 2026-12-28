"""Small helpers that create or look up test data."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Product


def product_id(session: Session, code: str) -> int:
    """The id of a seeded product, e.g. product_id(session, "MINI_PAV")."""
    return session.scalars(select(Product.id).where(Product.code == code)).one()
