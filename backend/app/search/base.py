"""One interface, two implementations: Elasticsearch locally, Postgres on AWS."""

from typing import Protocol

from sqlalchemy.orm import Session

from app.models import Customer, Order
from app.schemas.search import SearchQuery, SearchResult


class SearchBackend(Protocol):
    # False when search reads the tables directly, so there is no index to keep in step.
    needs_sync: bool

    def index_customer(self, session: Session, customer: Customer) -> None:
        """Index the customer and their orders (orders carry the customer's name and phone)."""

    def index_order(self, order: Order) -> None: ...

    def search(self, session: Session, query: SearchQuery) -> SearchResult: ...

    def rebuild(self, session: Session) -> int:
        """Index everything from scratch; returns the number of documents indexed."""
        ...
