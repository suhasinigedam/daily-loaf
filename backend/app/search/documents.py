"""Turn database rows into search documents (fields as in mapping.py)."""

from typing import Any

from app.clock import format_month
from app.models import Customer, Order


def customer_id(entity_id: int) -> str:
    return f"customer-{entity_id}"


def order_id(entity_id: int) -> str:
    return f"order-{entity_id}"


def _sorted_items(order: Order) -> list[Any]:
    return sorted(order.items, key=lambda i: (i.product.sort_order, i.product_id))


def item_summary(order: Order) -> str:
    """ "20× Mini pav, 10× Medium pav", in menu order."""
    return ", ".join(f"{i.quantity}× {i.product.name}" for i in _sorted_items(order))


def order_title(order_id: int, customer_name: str) -> str:
    return f"Order #{order_id} · {customer_name}"


def customer_doc(c: Customer) -> dict[str, Any]:
    return {
        "kind": "customer",
        "entity_id": c.id,
        "customer_id": c.id,
        "customer_name": c.name,
        "customer_phone": c.phone,
        "notes": c.notes,
        "is_active": c.is_active,
    }


def order_doc(o: Order) -> dict[str, Any]:
    return {
        "kind": "order",
        "entity_id": o.id,
        "customer_id": o.customer_id,
        "customer_name": o.customer.name,
        "customer_phone": o.customer.phone,
        "notes": o.notes,
        "is_active": o.customer.is_active,
        "delivery_date": o.delivery_date.isoformat(),
        "month": format_month(o.delivery_date),
        "status": o.status.value,
        "source": o.source.value,
        "total_cents": sum(i.quantity * i.unit_price_cents for i in o.items),
        "items": [
            {
                "product_code": i.product.code,
                "product_name": i.product.name,
                "quantity": i.quantity,
            }
            for i in _sorted_items(o)
        ],
    }
