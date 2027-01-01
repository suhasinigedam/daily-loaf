"""Order rules: price snapshots, who can order, what can change, and the billing lock."""

from collections.abc import Collection, Sequence
from datetime import date

from sqlalchemy.orm import Session

from app.domain.enums import OrderStatus
from app.domain.order_status import check_transition, is_editable
from app.errors import DomainError, ErrorCode
from app.models import Order, OrderItem
from app.models.base import touch
from app.repositories import orders as repo
from app.schemas.orders import OrderIn
from app.search.sync import mark_dirty
from app.services.customers import get_active_customer
from app.services.period_lock import assert_period_open
from app.services.rates import rate_for


def get_order(session: Session, order_id: int) -> Order:
    order = repo.get(session, order_id)
    if order is None:
        raise DomainError(ErrorCode.NOT_FOUND, "Order not found", field="order_id")
    return order


def search(
    session: Session,
    *,
    date_from: date | None,
    date_to: date | None,
    statuses: Collection[OrderStatus],
    customer_id: int | None,
    limit: int,
    offset: int,
) -> tuple[Sequence[Order], int]:
    return repo.search(
        session,
        date_from=date_from,
        date_to=date_to,
        statuses=statuses,
        customer_id=customer_id,
        limit=limit,
        offset=offset,
    )


def _prices(session: Session, data: OrderIn) -> dict[int, int]:
    """{product_id: unit price on the delivery date}. Refuses unknown or retired products."""
    products = repo.products_by_id(session, [i.product_id for i in data.items])
    prices: dict[int, int] = {}
    for n, item in enumerate(data.items):
        product = products.get(item.product_id)
        field = f"items.{n}.product_id"
        if product is None:
            raise DomainError(ErrorCode.VALIDATION_ERROR, "Unknown product", field=field)
        if not product.is_active:
            raise DomainError(
                ErrorCode.VALIDATION_ERROR, f"{product.name} is no longer sold", field=field
            )
        # The snapshot: the price is copied into the order, so a later price change
        # never alters an order that was already taken.
        prices[item.product_id] = rate_for(session, item.product_id, data.delivery_date)
    return prices


def create(session: Session, data: OrderIn, username: str) -> Order:
    get_active_customer(session, data.customer_id)
    prices = _prices(session, data)
    order = Order(
        customer_id=data.customer_id,
        delivery_date=data.delivery_date,
        source=data.source,
        notes=data.notes,
    )
    touch(order, username)
    for item in data.items:
        line = OrderItem(
            product_id=item.product_id,
            quantity=item.quantity,
            unit_price_cents=prices[item.product_id],
        )
        touch(line, username)
        order.items.append(line)
    session.add(order)  # the order and its items are saved together, in one transaction
    session.flush()
    mark_dirty(session, "order", order.id)
    return get_order(session, order.id)


def replace(session: Session, order_id: int, data: OrderIn, username: str) -> Order:
    order = get_order(session, order_id)
    if not is_editable(order.status):
        raise DomainError(
            ErrorCode.ORDER_NOT_EDITABLE, "Orders can only be edited before prep starts"
        )
    get_active_customer(session, data.customer_id)
    prices = _prices(session, data)  # re-copied: the delivery date may have changed

    order.customer_id = data.customer_id
    order.delivery_date = data.delivery_date
    order.source = data.source
    order.notes = data.notes
    touch(order, username)

    # Update matching lines in place, drop the missing ones, add the new ones. Deleting
    # everything and re-inserting would clash with the one-line-per-product rule mid-flush.
    wanted = {i.product_id: i.quantity for i in data.items}
    for line in list(order.items):
        if line.product_id not in wanted:
            order.items.remove(line)  # delete-orphan removes the row
            continue
        line.quantity = wanted.pop(line.product_id)
        line.unit_price_cents = prices[line.product_id]
        touch(line, username)
    for product_id, quantity in wanted.items():
        line = OrderItem(
            product_id=product_id, quantity=quantity, unit_price_cents=prices[product_id]
        )
        touch(line, username)
        order.items.append(line)

    session.flush()
    mark_dirty(session, "order", order.id)
    session.expire(order)  # reload items and customer, so the response shows the saved state
    return get_order(session, order.id)


def change_status(session: Session, order_id: int, target: OrderStatus, username: str) -> Order:
    order = get_order(session, order_id)
    check_transition(order.status, target)
    if target is OrderStatus.DELIVERED:
        # A delivery adds to the customer's bill for that month, so the month must be open.
        assert_period_open(session, order.customer_id, order.delivery_date, "status")
    order.status = target
    touch(order, username)
    session.flush()
    mark_dirty(session, "order", order.id)
    return order
