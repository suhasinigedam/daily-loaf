import pytest
from elasticsearch import Elasticsearch
from pydantic import ValidationError

from app.config import Settings
from app.search.mapping import INDEX_NAME, ensure_index, recreate_index


@pytest.fixture
def es(es_url: str) -> Elasticsearch:
    return Elasticsearch(es_url)


def test_index_created_with_mapping(es: Elasticsearch) -> None:
    recreate_index(es)
    props = es.indices.get_mapping(index=INDEX_NAME)[INDEX_NAME]["mappings"]["properties"]
    assert props["items"]["type"] == "nested"
    assert props["items"]["properties"]["product_code"]["type"] == "keyword"
    assert props["status"]["type"] == "keyword"
    assert props["delivery_date"]["type"] == "date"
    assert props["customer_name"]["analyzer"] == "folded"
    assert props["customer_name"]["fields"]["raw"]["type"] == "keyword"


def test_unknown_fields_are_rejected(es: Elasticsearch) -> None:
    # dynamic: strict means a typo in a field name fails loudly instead of creating a new field.
    from elasticsearch import BadRequestError

    recreate_index(es)
    with pytest.raises(BadRequestError):
        es.index(index=INDEX_NAME, document={"kind": "customer", "custmer_name": "typo"})


def test_folding_analyzer(es: Elasticsearch) -> None:
    recreate_index(es)
    tokens = es.indices.analyze(index=INDEX_NAME, analyzer="folded", text="Müller Bäckerei")
    assert [t["token"] for t in tokens["tokens"]] == ["muller", "backerei"]


def test_ensure_index_is_idempotent(es: Elasticsearch) -> None:
    recreate_index(es)
    es.index(index=INDEX_NAME, document={"kind": "customer", "customer_name": "Asha"}, refresh=True)
    ensure_index(es)  # already there: must not delete the data
    ensure_index(es)
    assert es.count(index=INDEX_NAME)["count"] == 1


def test_elasticsearch_needs_url() -> None:
    with pytest.raises(ValidationError, match="ELASTICSEARCH_URL"):
        Settings(
            _env_file=None,
            database_url="postgresql+psycopg://unused",
            bills_bucket="b",
            business_name="x",
            business_address="y",
            jwt_secret="test-secret-that-is-at-least-32-characters-long",  # gitleaks:allow
            search_backend="elasticsearch",
            elasticsearch_url=None,
        )


def test_postgres_search_needs_no_url() -> None:
    settings = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://unused",
        bills_bucket="b",
        business_name="x",
        business_address="y",
        jwt_secret="test-secret-that-is-at-least-32-characters-long",  # gitleaks:allow
    )
    assert settings.search_backend == "postgres"
