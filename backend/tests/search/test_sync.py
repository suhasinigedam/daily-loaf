"""Elasticsearch-only behaviour, and keeping the index in step with the database."""

import logging

from elasticsearch import Elasticsearch

from app.search.mapping import INDEX_NAME
from app.search.pg_backend import PostgresBackend
from app.search.sync import apply_pending, discard_pending, mark_dirty
from tests.factories import make_customer
from tests.search.test_search_contract import seed

URL = "/api/v1/search"


def test_typo_tolerance(es_client, session):
    seed(es_client, session)
    hits = es_client.get(f"{URL}?q=ahsa").json()["hits"]
    assert any(h["title"] == "Asha Patil" for h in hits)


def test_highlight_is_escaped(es_client, session):
    es_client.post("/api/v1/customers", json={"name": "<script>x</script> Asha"})
    h = es_client.get(f"{URL}?q=asha").json()["hits"][0]["highlight"]
    assert "<script>" not in h and "&lt;script&gt;" in h and "<em>" in h


def test_index_down_does_not_block_writes(client_with_dead_es, caplog):
    with caplog.at_level(logging.WARNING):
        r = client_with_dead_es.post("/api/v1/customers", json={"name": "Asha"})
    assert r.status_code == 201
    assert "search_sync_failed" in caplog.text


def test_reindex_rebuilds(es_client, session, es_url):
    seed(es_client, session)
    Elasticsearch(es_url).indices.delete(index=INDEX_NAME)
    assert es_client.post(f"{URL}/reindex").json()["indexed"] == 5  # 2 customers + 3 orders
    assert es_client.get(f"{URL}?q=asha").json()["total"] == 3


def test_postgres_reindex_has_nothing_to_do(client):
    assert client.post(f"{URL}/reindex").json() == {"indexed": 0}


class Recorder:
    needs_sync = True

    def __init__(self, fail: bool = False) -> None:
        self.calls: list[tuple[str, int]] = []
        self.fail = fail

    def index_customer(self, session, customer):
        if self.fail:
            raise ConnectionError("down")
        self.calls.append(("customer", customer.id))

    def index_order(self, order):
        self.calls.append(("order", order.id))


def test_marks_are_applied_once(session):
    c = make_customer(session)
    mark_dirty(session, "customer", c.id)
    mark_dirty(session, "customer", c.id)  # twice in one request: indexed once
    backend = Recorder()
    apply_pending(session, backend)
    apply_pending(session, backend)  # the next request starts clean
    assert backend.calls == [("customer", c.id)]


def test_rolled_back_changes_are_not_indexed(session):
    c = make_customer(session)
    mark_dirty(session, "customer", c.id)
    discard_pending(session)
    backend = Recorder()
    apply_pending(session, backend)
    assert backend.calls == []


def test_a_failure_is_logged_and_the_rest_still_indexed(session, caplog):
    c = make_customer(session)
    mark_dirty(session, "customer", c.id)
    mark_dirty(session, "order", 999_999)  # deleted meanwhile: skipped quietly
    with caplog.at_level(logging.WARNING):
        apply_pending(session, Recorder(fail=True))
    assert [r.message for r in caplog.records] == ["search_sync_failed"]
    assert caplog.records[0].kind == "customer"


def test_postgres_backend_loads_nothing(session):
    c = make_customer(session)
    mark_dirty(session, "customer", c.id)
    apply_pending(session, PostgresBackend())
    assert "search_dirty" not in session.info
