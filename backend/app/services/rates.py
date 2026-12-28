"""Price rules: what a product costs on a date, and adding a new price."""

from collections.abc import Sequence
from datetime import date

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.pricing import resolve_rate
from app.errors import DomainError, ErrorCode
from app.models import Product, ProductRate
from app.models.base import touch
from app.repositories import products as repo


def get_product(session: Session, product_id: int) -> Product:
    product = session.get(Product, product_id)
    if product is None:
        raise DomainError(ErrorCode.NOT_FOUND, "Product not found", field="product_id")
    return product


def rate_for(session: Session, product_id: int, on: date) -> int:
    """The price of one product on a date. Orders use this to copy the price (BE-7)."""
    return resolve_rate(repo.rate_pairs(session, product_id), on)


def prices_on(session: Session, on: date) -> dict[int, int | None]:
    """{product_id: price or None} for every active product."""
    prices = repo.current_prices(session, on)
    return {p.id: prices.get(p.id) for p in repo.active_products(session)}


def rate_history(session: Session, product_id: int) -> Sequence[ProductRate]:
    get_product(session, product_id)
    return repo.rates_newest_first(session, product_id)


def add_rate(
    session: Session, product_id: int, price_cents: int, effective_from: date, username: str
) -> ProductRate:
    get_product(session, product_id)  # check first, so a missing product is a 404, not a 409
    rate = ProductRate(
        product_id=product_id, price_cents=price_cents, effective_from=effective_from
    )
    touch(rate, username)
    try:
        # A savepoint: if the insert breaks the unique rule, only this step is undone and
        # the request's session stays usable.
        with session.begin_nested():
            session.add(rate)
    except IntegrityError:
        raise DomainError(
            ErrorCode.RATE_EXISTS, "A price already starts on this date", field="effective_from"
        ) from None
    return rate
