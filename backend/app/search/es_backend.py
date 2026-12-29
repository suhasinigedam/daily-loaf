"""Search with Elasticsearch: typo tolerance, relevance ranking and highlighting."""

from collections.abc import Iterable, Iterator
from datetime import date
from typing import Any

from elasticsearch import Elasticsearch, helpers
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.domain.enums import OrderStatus
from app.models import Customer, Order, OrderItem, Product
from app.schemas.search import Facets, ProductTotal, SearchHit, SearchQuery, SearchResult
from app.search.documents import (
    customer_doc,
    customer_id,
    order_doc,
    order_id,
    order_title,
)
from app.search.mapping import INDEX_NAME, recreate_index


def _with_details(stmt: Any) -> Any:
    return stmt.options(
        joinedload(Order.customer),
        selectinload(Order.items).selectinload(OrderItem.product),
    )


def _actions(customers: Iterable[Customer], orders: Iterable[Order]) -> Iterator[dict[str, Any]]:
    for c in customers:
        yield {"_index": INDEX_NAME, "_id": customer_id(c.id), "_source": customer_doc(c)}
    for o in orders:
        yield {"_index": INDEX_NAME, "_id": order_id(o.id), "_source": order_doc(o)}


class ElasticsearchBackend:
    needs_sync = True

    def __init__(self, es: Elasticsearch) -> None:
        self.es = es

    def index_customer(self, session: Session, customer: Customer) -> None:
        # The orders repeat the customer's name and phone, so they change with the customer.
        orders = session.scalars(
            _with_details(select(Order).where(Order.customer_id == customer.id))
        ).all()
        # refresh="wait_for": searchable as soon as the request that changed it returns.
        helpers.bulk(self.es, _actions([customer], orders), refresh="wait_for")

    def index_order(self, order: Order) -> None:
        self.es.index(
            index=INDEX_NAME, id=order_id(order.id), document=order_doc(order), refresh="wait_for"
        )

    def rebuild(self, session: Session) -> int:
        recreate_index(self.es)
        customers = session.scalars(select(Customer)).all()
        orders = session.scalars(_with_details(select(Order))).all()
        indexed, _ = helpers.bulk(self.es, _actions(customers, orders), refresh="wait_for")
        return indexed

    def search(self, session: Session, query: SearchQuery) -> SearchResult:
        filters: list[dict[str, Any]] = []
        if query.kind:
            filters.append({"term": {"kind": query.kind}})
        if query.status:
            filters.append({"term": {"status": query.status.value}})
        if query.month:
            filters.append({"term": {"month": query.month}})

        if query.q:
            must: dict[str, Any] = {
                "bool": {
                    "should": [
                        {
                            "multi_match": {
                                "query": query.q,
                                "fields": ["customer_name^3", "customer_phone", "notes"],
                                "fuzziness": "AUTO",  # "ahsa" still finds "Asha"
                            }
                        },
                        {
                            "nested": {
                                "path": "items",
                                "query": {"match": {"items.product_name": query.q}},
                            }
                        },
                    ],
                    "minimum_should_match": 1,
                }
            }
        else:
            must = {"match_all": {}}

        r = self.es.search(
            index=INDEX_NAME,
            query={"bool": {"must": [must], "filter": filters}},
            size=query.limit,
            track_total_hits=True,
            sort=[
                "_score",
                {"delivery_date": {"order": "desc", "missing": "_first"}},
                {"entity_id": "desc"},
            ],
            aggs={
                "kind": {"terms": {"field": "kind"}},
                "status": {"terms": {"field": "status"}},
                "month": {"terms": {"field": "month", "size": 24}},
                "items": {
                    "nested": {"path": "items"},
                    "aggs": {
                        "products": {
                            "terms": {"field": "items.product_code", "size": 100},
                            "aggs": {"quantity": {"sum": {"field": "items.quantity"}}},
                        }
                    },
                },
            },
            highlight={
                # encoder html: text from the database is escaped; only our <em> tags are added.
                "encoder": "html",
                "fields": {"customer_name": {}, "notes": {}},
            },
        )

        def counts(name: str) -> dict[str, int]:
            buckets = r["aggregations"][name]["buckets"]
            return {b["key"]: b["doc_count"] for b in buckets if b["doc_count"]}

        quantities = {
            b["key"]: int(b["quantity"]["value"])
            for b in r["aggregations"]["items"]["products"]["buckets"]
        }
        # Names and menu order come from the database, the one source of truth.
        products = session.scalars(
            select(Product).where(Product.code.in_(quantities)).order_by(Product.sort_order)
        ).all()

        return SearchResult(
            total=r["hits"]["total"]["value"],
            hits=[self._hit(h) for h in r["hits"]["hits"]],
            facets=Facets(
                kind=counts("kind"),
                status=counts("status"),
                month=dict(sorted(counts("month").items(), reverse=True)),
            ),
            product_totals=[
                ProductTotal(product_code=p.code, product_name=p.name, quantity=quantities[p.code])
                for p in products
                if quantities[p.code]
            ],
        )

    @staticmethod
    def _hit(h: dict[str, Any]) -> SearchHit:
        s = h["_source"]
        fragments = h.get("highlight", {})
        highlight = next(iter(fragments.get("customer_name", fragments.get("notes", []))), None)
        if s["kind"] == "customer":
            return SearchHit(
                kind="customer",
                id=s["entity_id"],
                title=s["customer_name"],
                subtitle=s.get("customer_phone"),
                highlight=highlight,
            )
        return SearchHit(
            kind="order",
            id=s["entity_id"],
            title=order_title(s["entity_id"], s["customer_name"]),
            subtitle=", ".join(f"{i['quantity']}× {i['product_name']}" for i in s["items"]),
            delivery_date=date.fromisoformat(s["delivery_date"]),
            status=OrderStatus(s["status"]),
            total_cents=s["total_cents"],
            highlight=highlight,
        )
