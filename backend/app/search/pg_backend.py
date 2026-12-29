"""Search straight from the tables with ILIKE: no extra service to run or pay for on AWS.

Same answers as Elasticsearch for exact text; no typo tolerance and no highlighting.
"""

from sqlalchemy import (
    ColumnElement,
    Select,
    SQLColumnExpression,
    and_,
    exists,
    false,
    func,
    or_,
    select,
    true,
)
from sqlalchemy.orm import Session, joinedload, selectinload

from app.clock import next_month, parse_month
from app.models import Customer, Order, OrderItem, Product
from app.repositories.customers import _escape_like
from app.schemas.search import (
    Facets,
    ProductTotal,
    SearchHit,
    SearchQuery,
    SearchResult,
)
from app.search.documents import item_summary, order_title


class PostgresBackend:
    needs_sync = False

    # Nothing to index: every search reads the current rows.
    def index_customer(self, session: Session, customer: Customer) -> None:
        return None

    def index_order(self, order: Order) -> None:
        return None

    def rebuild(self, session: Session) -> int:
        return 0

    def search(self, session: Session, query: SearchQuery) -> SearchResult:
        pattern = f"%{_escape_like(query.q)}%"

        def like(column: SQLColumnExpression[str | None]) -> ColumnElement[bool]:
            return column.ilike(pattern, escape="\\")

        # --- which customers and orders match ---
        if query.orders_only or query.kind == "order":
            customer_match: ColumnElement[bool] = false()
        elif query.q:
            customer_match = or_(like(Customer.name), like(Customer.phone), like(Customer.notes))
        else:
            customer_match = true()

        order_filters: list[ColumnElement[bool]] = []
        if query.kind == "customer":
            order_filters.append(false())
        if query.q:
            # correlate(Order): link to the outer order only. The totals query below also
            # joins order_items and products, which must not be absorbed into this subquery.
            product_named = exists(
                select(OrderItem.id)
                .join(Product, Product.id == OrderItem.product_id)
                .where(OrderItem.order_id == Order.id, like(Product.name))
                .correlate(Order)
            )
            order_filters.append(
                or_(like(Customer.name), like(Customer.phone), like(Order.notes), product_named)
            )
        if query.status is not None:
            order_filters.append(Order.status == query.status)
        if query.month is not None:
            start = parse_month(query.month)
            order_filters.append(
                and_(Order.delivery_date >= start, Order.delivery_date < next_month(start))
            )
        order_match = and_(true(), *order_filters)

        def orders[*Ts](stmt: Select[*Ts]) -> Select[*Ts]:
            return stmt.join(Customer, Customer.id == Order.customer_id).where(order_match)

        customer_count = session.scalar(
            select(func.count()).select_from(Customer).where(customer_match)
        )
        order_count = session.scalar(orders(select(func.count()).select_from(Order)))
        customer_count, order_count = customer_count or 0, order_count or 0

        # --- the hits: customers by name first, then the newest orders ---
        customers = session.scalars(
            select(Customer)
            .where(customer_match)
            .order_by(Customer.name, Customer.id)
            .limit(query.limit)
        ).all()
        hits = [
            SearchHit(kind="customer", id=c.id, title=c.name, subtitle=c.phone) for c in customers
        ]
        room = query.limit - len(hits)
        if room > 0:
            found = session.scalars(
                orders(select(Order))
                .options(
                    joinedload(Order.customer),
                    selectinload(Order.items).selectinload(OrderItem.product),
                )
                .order_by(Order.delivery_date.desc(), Order.id.desc())
                .limit(room)
            ).all()
            hits += [
                SearchHit(
                    kind="order",
                    id=o.id,
                    title=order_title(o.id, o.customer.name),
                    subtitle=item_summary(o),
                    delivery_date=o.delivery_date,
                    status=o.status,
                    total_cents=sum(i.quantity * i.unit_price_cents for i in o.items),
                )
                for o in found
            ]

        # --- counts for the filters, and what the matching orders add up to ---
        month = func.to_char(Order.delivery_date, "YYYY-MM")
        status_counts = session.execute(
            orders(select(Order.status, func.count()).select_from(Order)).group_by(Order.status)
        ).all()
        month_counts = session.execute(
            orders(select(month, func.count()).select_from(Order)).group_by(month)
        ).all()
        quantity = func.sum(OrderItem.quantity)
        totals = session.execute(
            orders(
                select(Product.code, Product.name, quantity)
                .select_from(Order)
                .join(OrderItem, OrderItem.order_id == Order.id)
                .join(Product, Product.id == OrderItem.product_id)
            )
            .group_by(Product.id, Product.code, Product.name, Product.sort_order)
            .order_by(Product.sort_order, Product.id)
        ).all()

        kinds = {"customer": customer_count, "order": order_count}
        return SearchResult(
            total=customer_count + order_count,
            hits=hits,
            facets=Facets(
                kind={k: n for k, n in kinds.items() if n},
                status={s.value: n for s, n in status_counts},
                month={m: n for m, n in sorted(month_counts, reverse=True)},
            ),
            product_totals=[
                ProductTotal(product_code=c, product_name=n, quantity=q) for c, n, q in totals
            ],
        )
