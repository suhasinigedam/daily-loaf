"""Keep the index in step with the database, after the database has committed.

Postgres is the source of truth. If indexing fails, the write has still succeeded:
we log a warning, and POST /search/reindex (or python -m app.search.reindex) repairs it.
"""

import logging

from sqlalchemy.orm import Session

from app.models import Customer
from app.repositories import orders as orders_repo
from app.schemas.search import DocKind
from app.search.base import SearchBackend

log = logging.getLogger(__name__)

_KEY = "search_dirty"


def mark_dirty(session: Session, kind: DocKind, entity_id: int) -> None:
    """Remember that this customer or order changed; it is indexed after the commit."""
    session.info.setdefault(_KEY, set()).add((kind, entity_id))


def discard_pending(session: Session) -> None:
    """After a rollback nothing changed, so there is nothing to index."""
    session.info.pop(_KEY, None)


def apply_pending(session: Session, backend: SearchBackend) -> None:
    """Index everything marked dirty. Never raises: a search problem must not fail a write."""
    pending: set[tuple[DocKind, int]] = session.info.pop(_KEY, set())
    if not backend.needs_sync:
        return
    for kind, entity_id in sorted(pending):
        try:
            if kind == "customer":
                customer = session.get(Customer, entity_id)
                if customer is not None:
                    backend.index_customer(session, customer)
            else:
                order = orders_repo.get(session, entity_id)
                if order is not None:
                    backend.index_order(order)
        except Exception:
            log.warning(
                "search_sync_failed",
                extra={"kind": kind, "entity_id": entity_id},
                exc_info=True,
            )
