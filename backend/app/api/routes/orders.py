"""Orders: list with filters, create, read, replace, change status. Login required."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import SessionDep, UserDep
from app.domain.enums import OrderStatus
from app.models import Order
from app.schemas.common import Page
from app.schemas.orders import OrderIn, OrderItemOut, OrderOut, StatusChange
from app.services import orders as service

router = APIRouter(prefix="/orders", tags=["orders"])


def to_out(order: Order) -> OrderOut:
    lines = sorted(order.items, key=lambda i: i.product.sort_order)
    items = [
        OrderItemOut(
            product_id=i.product_id,
            product_code=i.product.code,
            product_name=i.product.name,
            quantity=i.quantity,
            unit_price_cents=i.unit_price_cents,
            line_total_cents=i.quantity * i.unit_price_cents,
        )
        for i in lines
    ]
    return OrderOut(
        id=order.id,
        customer_id=order.customer_id,
        customer_name=order.customer.name,
        delivery_date=order.delivery_date,
        source=order.source,
        status=order.status,
        notes=order.notes,
        items=items,
        total_cents=sum(i.line_total_cents for i in items),
        created_at=order.created_at,
        created_by=order.created_by,
    )


@router.get("")
def list_orders(
    session: SessionDep,
    user: UserDep,
    date_from: date | None = None,
    date_to: date | None = None,
    status: Annotated[list[OrderStatus], Query()] = [],  # noqa: B006 (FastAPI copies it)
    customer_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[OrderOut]:
    rows, total = service.search(
        session,
        date_from=date_from,
        date_to=date_to,
        statuses=status,
        customer_id=customer_id,
        limit=limit,
        offset=offset,
    )
    return Page(items=[to_out(o) for o in rows], total=total)


@router.post("", status_code=201)
def create_order(body: OrderIn, session: SessionDep, user: UserDep) -> OrderOut:
    return to_out(service.create(session, body, user.username))


@router.get("/{order_id}")
def get_order(order_id: int, session: SessionDep, user: UserDep) -> OrderOut:
    return to_out(service.get_order(session, order_id))


@router.put("/{order_id}")
def replace_order(order_id: int, body: OrderIn, session: SessionDep, user: UserDep) -> OrderOut:
    return to_out(service.replace(session, order_id, body, user.username))


@router.post("/{order_id}/status")
def change_status(
    order_id: int, body: StatusChange, session: SessionDep, user: UserDep
) -> OrderOut:
    return to_out(service.change_status(session, order_id, body.status, user.username))
