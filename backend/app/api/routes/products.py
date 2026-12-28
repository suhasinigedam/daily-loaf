"""Products with their price on a date, price history, and new prices. Login required."""

from datetime import date

from fastapi import APIRouter

from app.api.deps import SessionDep, UserDep
from app.clock import today_berlin
from app.repositories import products as repo
from app.schemas.products import ProductOut, RateIn, RateOut
from app.services import rates

router = APIRouter(tags=["products"])


@router.get("/products")
def list_products(session: SessionDep, user: UserDep, on: date | None = None) -> list[ProductOut]:
    """Active products in display order, each with the price on `on` (default: today, Berlin)."""
    day = on or today_berlin()
    prices = rates.prices_on(session, day)
    return [
        ProductOut(
            id=p.id,
            code=p.code,
            name=p.name,
            sort_order=p.sort_order,
            price_cents=prices.get(p.id),
        )
        for p in repo.active_products(session)
    ]


@router.get("/products/{product_id}/rates")
def list_rates(product_id: int, session: SessionDep, user: UserDep) -> list[RateOut]:
    return [RateOut.model_validate(r) for r in rates.rate_history(session, product_id)]


@router.post("/rates", status_code=201)
def create_rate(body: RateIn, session: SessionDep, user: UserDep) -> RateOut:
    rate = rates.add_rate(
        session, body.product_id, body.price_cents, body.effective_from, user.username
    )
    return RateOut.model_validate(rate)
