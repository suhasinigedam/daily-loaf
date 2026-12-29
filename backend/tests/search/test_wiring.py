"""The real get_session, and choosing the backend from the settings."""

import logging
from types import SimpleNamespace

import pytest

from app.db import get_session
from app.search.es_backend import ElasticsearchBackend
from app.search.factory import elasticsearch_client, make_search_backend
from app.search.pg_backend import PostgresBackend
from app.search.sync import mark_dirty


class FakeSession:
    def __init__(self) -> None:
        self.info: dict = {}
        self.events: list[str] = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def commit(self):
        self.events.append("commit")

    def rollback(self):
        self.events.append("rollback")


class FakeBackend:
    needs_sync = True

    def __init__(self, session: FakeSession) -> None:
        self.session = session

    def index_customer(self, session, customer):
        self.session.events.append("index")

    def index_order(self, order):
        self.session.events.append("index")


def request_for(session: FakeSession):
    backend = FakeBackend(session)
    state = SimpleNamespace(session_factory=lambda: session, search=backend)
    return SimpleNamespace(app=SimpleNamespace(state=state))


def test_index_after_commit(monkeypatch):
    session = FakeSession()
    monkeypatch.setattr("app.search.sync.orders_repo.get", lambda s, i: SimpleNamespace(id=i))
    deps = get_session(request_for(session))
    mark_dirty(next(deps), "order", 1)
    with pytest.raises(StopIteration):
        next(deps)
    assert session.events == ["commit", "index"]  # never before the data is saved


def test_nothing_indexed_after_rollback():
    session = FakeSession()
    deps = get_session(request_for(session))
    mark_dirty(next(deps), "order", 1)
    with pytest.raises(ValueError):
        deps.throw(ValueError("route failed"))
    assert session.events == ["rollback"]
    assert session.info == {}


def test_postgres_backend_by_default(test_settings):
    assert isinstance(make_search_backend(test_settings), PostgresBackend)


def test_elasticsearch_backend_creates_the_index(test_settings, es_url):
    settings = test_settings.model_copy(
        update={"search_backend": "elasticsearch", "elasticsearch_url": es_url}
    )
    backend = make_search_backend(settings)
    assert isinstance(backend, ElasticsearchBackend)
    assert backend.es.indices.exists(index="daily-loaf-search")


def test_api_starts_while_elasticsearch_is_down(test_settings, caplog):
    settings = test_settings.model_copy(
        update={"search_backend": "elasticsearch", "elasticsearch_url": "http://localhost:1"}
    )
    with caplog.at_level(logging.WARNING):
        assert isinstance(make_search_backend(settings), ElasticsearchBackend)
    assert "search_index_unavailable" in caplog.text


def test_elasticsearch_client_needs_url(test_settings):
    with pytest.raises(ValueError, match="ELASTICSEARCH_URL"):
        elasticsearch_client(test_settings)
