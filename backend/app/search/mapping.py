"""The search index: one index holding customers and orders, with an explicit mapping.

An explicit mapping makes search predictable: Elasticsearch never guesses a field's type.
"""

from typing import Any

from elasticsearch import Elasticsearch

INDEX_NAME = "daily-loaf-search"

# Text fields that people search by name: lower-cased and with accents folded, so
# "müller", "Muller" and "MÜLLER" all match "Müller".
_FOLDED_TEXT: dict[str, Any] = {"type": "text", "analyzer": "folded"}

INDEX_BODY: dict[str, Any] = {
    "settings": {
        "number_of_shards": 1,
        "number_of_replicas": 0,  # one node locally and in CI: replicas could never be placed
        "analysis": {
            "analyzer": {
                "folded": {
                    "type": "custom",
                    "tokenizer": "standard",
                    "filter": ["lowercase", "asciifolding"],
                }
            }
        },
    },
    "mappings": {
        "dynamic": "strict",  # an unknown field is an error, not a silently guessed new field
        "properties": {
            "kind": {"type": "keyword"},  # "customer" or "order"
            "entity_id": {"type": "integer"},
            "customer_id": {"type": "integer"},
            "customer_name": {
                **_FOLDED_TEXT,
                # .raw is the exact name, for sorting and aggregations ("orders per customer").
                "fields": {"raw": {"type": "keyword"}},
            },
            "customer_phone": _FOLDED_TEXT,
            "notes": _FOLDED_TEXT,
            "is_active": {"type": "boolean"},
            "delivery_date": {"type": "date"},
            "month": {"type": "keyword"},  # "2026-10": matched exactly, never analysed
            "status": {"type": "keyword"},
            "source": {"type": "keyword"},
            "total_cents": {"type": "integer"},
            # nested keeps each item's fields together, so "MINI_PAV with quantity 20" matches
            # only an item that has both, not MINI_PAV x 5 plus another product x 20.
            "items": {
                "type": "nested",
                "properties": {
                    "product_code": {"type": "keyword"},
                    "product_name": _FOLDED_TEXT,
                    "quantity": {"type": "integer"},
                },
            },
        },
    },
}


def ensure_index(es: Elasticsearch) -> None:
    """Create the index if it's missing. Safe to call at every start-up: existing data stays."""
    if not es.indices.exists(index=INDEX_NAME):
        es.indices.create(index=INDEX_NAME, **INDEX_BODY)


def recreate_index(es: Elasticsearch) -> None:
    """Delete the index (and all its documents) and create it fresh. Used by tests and reindex."""
    es.indices.delete(index=INDEX_NAME, ignore_unavailable=True)
    es.indices.create(index=INDEX_NAME, **INDEX_BODY)
