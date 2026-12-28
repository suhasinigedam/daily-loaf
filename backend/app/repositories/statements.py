"""SQL for statements: one grouped query per kind of money, never one query per customer."""

from collections.abc import Sequence
from datetime import date

from sqlalchemy import Row, delete, func, select
from sqlalchemy.orm import Session

from app.domain.enums import OrderStatus, StatementStatus
from app.domain.statements import StatementLine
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

LINE_TOTAL = OrderItem.quantity * OrderItem.unit_price_cents


# --- billing months ---


def generated_months(session: Session) -> set[date]:
    return set(session.scalars(select(BillingMonth.month)))


def ledger_start(session: Session) -> date | None:
    """The first month ever generated: balances count from here."""
    return session.scalar(select(func.min(BillingMonth.month)))


def has_draft(session: Session, month: date) -> bool:
    stmt = select(MonthlyStatement.id).where(
        MonthlyStatement.month == month, MonthlyStatement.status == StatementStatus.DRAFT
    )
    return session.scalar(stmt.limit(1)) is not None


# --- sums per customer: {customer_id: cents} ---


def delivered_totals(
    session: Session, start: date | None, end: date | None, customer_id: int | None = None
) -> dict[int, int]:
    """Delivered order totals with start <= delivery_date < end (either end may be open)."""
    stmt = (
        select(Order.customer_id, func.sum(LINE_TOTAL))
        .join(OrderItem, OrderItem.order_id == Order.id)
        .where(Order.status == OrderStatus.DELIVERED)
        .group_by(Order.customer_id)
    )
    if start:
        stmt = stmt.where(Order.delivery_date >= start)
    if end:
        stmt = stmt.where(Order.delivery_date < end)
    if customer_id is not None:
        stmt = stmt.where(Order.customer_id == customer_id)
    return {cid: int(total) for cid, total in session.execute(stmt)}


def payment_totals(
    session: Session, start: date | None, end: date | None, customer_id: int | None = None
) -> dict[int, int]:
    stmt = select(Payment.customer_id, func.sum(Payment.amount_cents)).group_by(Payment.customer_id)
    if start:
        stmt = stmt.where(Payment.paid_on >= start)
    if end:
        stmt = stmt.where(Payment.paid_on < end)
    if customer_id is not None:
        stmt = stmt.where(Payment.customer_id == customer_id)
    return {cid: int(total) for cid, total in session.execute(stmt)}


def adjustment_totals(
    session: Session, start: date | None, end: date | None, customer_id: int | None = None
) -> dict[int, int]:
    stmt = select(Adjustment.customer_id, func.sum(Adjustment.amount_cents)).group_by(
        Adjustment.customer_id
    )
    if start:
        stmt = stmt.where(Adjustment.applies_to_month >= start)
    if end:
        stmt = stmt.where(Adjustment.applies_to_month < end)
    if customer_id is not None:
        stmt = stmt.where(Adjustment.customer_id == customer_id)
    return {cid: int(total) for cid, total in session.execute(stmt)}


def closings(session: Session, month: date) -> dict[int, int]:
    stmt = select(MonthlyStatement.customer_id, MonthlyStatement.closing_cents).where(
        MonthlyStatement.month == month
    )
    return {cid: closing for cid, closing in session.execute(stmt)}


def issued_customer_ids(session: Session, month: date) -> set[int]:
    stmt = select(MonthlyStatement.customer_id).where(
        MonthlyStatement.month == month, MonthlyStatement.status == StatementStatus.ISSUED
    )
    return set(session.scalars(stmt))


def delete_drafts(session: Session, month: date) -> None:
    session.execute(
        delete(MonthlyStatement).where(
            MonthlyStatement.month == month, MonthlyStatement.status == StatementStatus.DRAFT
        )
    )


# --- reading statements ---


def statements(
    session: Session, month: date | None, customer_id: int | None
) -> Sequence[Row[MonthlyStatement, Customer]]:
    stmt = select(MonthlyStatement, Customer).join(
        Customer, Customer.id == MonthlyStatement.customer_id
    )
    if month is not None:
        stmt = stmt.where(MonthlyStatement.month == month)
    if customer_id is not None:
        stmt = stmt.where(MonthlyStatement.customer_id == customer_id)
    order = (MonthlyStatement.month.desc(), Customer.name, Customer.id)
    return session.execute(stmt.order_by(*order)).all()


def statement(session: Session, statement_id: int) -> Row[MonthlyStatement, Customer] | None:
    stmt = (
        select(MonthlyStatement, Customer)
        .join(Customer, Customer.id == MonthlyStatement.customer_id)
        .where(MonthlyStatement.id == statement_id)
    )
    return session.execute(stmt).first()


def lines(session: Session, customer_id: int, start: date, end: date) -> list[StatementLine]:
    stmt = (
        select(
            Order.delivery_date,
            Order.id,
            Product.name,
            OrderItem.quantity,
            OrderItem.unit_price_cents,
        )
        .join(OrderItem, OrderItem.order_id == Order.id)
        .join(Product, Product.id == OrderItem.product_id)
        .where(
            Order.customer_id == customer_id,
            Order.status == OrderStatus.DELIVERED,
            Order.delivery_date >= start,
            Order.delivery_date < end,
        )
        .order_by(Order.delivery_date, Order.id, Product.sort_order)
    )
    return [
        StatementLine(
            delivery_date=d,
            order_id=oid,
            product_name=name,
            quantity=qty,
            unit_price_cents=price,
            line_total_cents=qty * price,
        )
        for d, oid, name, qty, price in session.execute(stmt)
    ]
