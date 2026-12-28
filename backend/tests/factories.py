"""Small helpers that create or look up test data."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import OrderSource, OrderStatus, PaymentMethod, StatementStatus
from app.models import (
    Adjustment,
    BillingMonth,
    Customer,
    MonthlyStatement,
    Order,
    OrderItem,
    Payment,
    Product,
)
from app.models.base import touch
from app.services.rates import rate_for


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


def make_order(
    session: Session,
    customer: Customer,
    delivery_date: date,
    items: dict[str, int],
    status: OrderStatus = OrderStatus.PENDING,
) -> Order:
    """An order with prices copied from the rates, e.g. items={"ROTI": 5}."""
    order = Order(
        customer_id=customer.id,
        delivery_date=delivery_date,
        source=OrderSource.WHATSAPP,
        status=status,
    )
    touch(order, "test")
    for code, quantity in items.items():
        pid = product_id(session, code)
        line = OrderItem(
            product_id=pid,
            quantity=quantity,
            unit_price_cents=rate_for(session, pid, delivery_date),
        )
        touch(line, "test")
        order.items.append(line)
    session.add(order)
    session.flush()
    return order


def make_statement(
    session: Session,
    customer: Customer,
    month: date,
    status: StatementStatus = StatementStatus.ISSUED,
    closing_cents: int = 0,
) -> MonthlyStatement:
    statement = MonthlyStatement(
        customer_id=customer.id,
        month=month,
        opening_cents=0,
        orders_cents=closing_cents,
        payments_cents=0,
        adjustments_cents=0,
        closing_cents=closing_cents,
        status=status,
    )
    touch(statement, "test")
    session.add(statement)
    session.flush()
    return statement


def make_billing_month(session: Session, month: date) -> BillingMonth:
    billing_month = BillingMonth(month=month, generated_by="test")
    session.add(billing_month)
    session.flush()
    return billing_month


def make_payment(
    session: Session,
    customer: Customer,
    amount_cents: int,
    paid_on: date,
    method: PaymentMethod = PaymentMethod.CASH,
) -> Payment:
    payment = Payment(
        customer_id=customer.id, amount_cents=amount_cents, paid_on=paid_on, method=method
    )
    touch(payment, "test")
    session.add(payment)
    session.flush()
    return payment


def make_adjustment(
    session: Session, customer: Customer, amount_cents: int, month: date, reason: str = "Test"
) -> Adjustment:
    adjustment = Adjustment(
        customer_id=customer.id, amount_cents=amount_cents, applies_to_month=month, reason=reason
    )
    touch(adjustment, "test")
    session.add(adjustment)
    session.flush()
    return adjustment
