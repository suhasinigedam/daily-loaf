"""Pick the search backend from the settings."""

import logging

from elasticsearch import Elasticsearch

from app.config import Settings
from app.search.base import SearchBackend
from app.search.es_backend import ElasticsearchBackend
from app.search.mapping import ensure_index
from app.search.pg_backend import PostgresBackend

log = logging.getLogger(__name__)


def elasticsearch_client(settings: Settings) -> Elasticsearch:
    if not settings.elasticsearch_url:
        raise ValueError("ELASTICSEARCH_URL is not set")
    return Elasticsearch(settings.elasticsearch_url, request_timeout=5)


def make_search_backend(settings: Settings) -> SearchBackend:
    if settings.search_backend == "postgres":
        return PostgresBackend()
    es = elasticsearch_client(settings)
    try:
        ensure_index(es)
    except Exception:
        # The API still starts: writes work, search fails until Elasticsearch is back.
        log.warning("search_index_unavailable", exc_info=True)
    return ElasticsearchBackend(es)
