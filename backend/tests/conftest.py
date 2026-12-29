from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from elasticsearch import Elasticsearch
from fastapi import Request
from fastapi.testclient import TestClient
from moto import mock_aws
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session
from testcontainers.community.elasticsearch import ElasticSearchContainer
from testcontainers.community.postgres import PostgresContainer

from app.config import Settings
from app.db import get_session
from app.main import create_app
from app.models import User
from app.search.base import SearchBackend
from app.search.es_backend import ElasticsearchBackend
from app.search.mapping import recreate_index
from app.search.pg_backend import PostgresBackend
from app.search.sync import apply_pending, discard_pending
from app.security import hash_password
from app.storage import S3BillStore, s3_client


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        _env_file=None,
        environment="local",
        auth_mode="cognito",
        database_url="postgresql+psycopg://unused",
        cors_origins=["http://localhost:4200"],
        cognito_issuer="https://cognito-idp.eu-central-1.amazonaws.com/test-pool",
        cognito_client_id="test-client",
        bills_bucket="test-bills",
        business_name="Test Bakery",
        business_address="Teststraße 1, 60311 Frankfurt",
        jwt_secret="test-secret-that-is-at-least-32-characters-long",  # gitleaks:allow
    )


@pytest.fixture
def anon_client(test_settings: Settings) -> TestClient:
    return TestClient(create_app(test_settings))


BACKEND_DIR = Path(__file__).resolve().parents[1]


def alembic_cfg(url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


@pytest.fixture(scope="session")
def pg_url() -> Iterator[str]:
    """One throwaway Postgres for the whole test run, migrated to the latest version."""
    with PostgresContainer("postgres:16-alpine", driver="psycopg") as pg:
        url = pg.get_connection_url()
        command.upgrade(alembic_cfg(url), "head")
        yield url


@pytest.fixture(scope="session")
def engine(pg_url: str) -> Iterator[Engine]:
    eng = create_engine(pg_url)
    yield eng
    eng.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    """Each test runs inside a transaction that is rolled back afterwards."""
    with engine.connect() as connection:
        transaction = connection.begin()
        db = Session(bind=connection, join_transaction_mode="create_savepoint")
        try:
            yield db
        finally:
            db.close()
            transaction.rollback()


@pytest.fixture
def make_user(session: Session) -> Callable[..., User]:
    """Create a user in the test database: make_user("a@b.de", "password")."""

    def _make(email: str, password: str, is_active: bool = True) -> User:
        user = User(email=email, password_hash=hash_password(password), is_active=is_active)
        session.add(user)
        session.flush()
        return user

    return _make


@pytest.fixture
def bill_store() -> Iterator[S3BillStore]:
    """A private S3 bucket "test-bills" in moto: in memory, never real AWS."""
    with mock_aws():
        client = s3_client()
        client.create_bucket(
            Bucket="test-bills",
            CreateBucketConfiguration={"LocationConstraint": "eu-central-1"},
        )
        yield S3BillStore("test-bills", client)


def make_client(
    settings: Settings, session: Session, bill_store: S3BillStore, search: SearchBackend
) -> TestClient:
    """A test client whose API uses the test session, the moto bucket and this search backend."""
    app = create_app(settings, bill_store=bill_store, search_backend=search)

    def test_session(request: Request) -> Iterator[Session]:
        # Like get_session, with flush instead of commit (the test rolls everything back).
        try:
            yield session
            session.flush()
        except Exception:
            discard_pending(session)
            raise
        apply_pending(session, request.app.state.search)

    app.dependency_overrides[get_session] = test_session
    return TestClient(app)


def signed_in(client: TestClient, make_user: Callable[..., User]) -> TestClient:
    make_user("admin@example.com", "test-password-123")
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "test-password-123"},
    )
    client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    return client


@pytest.fixture
def db_client(test_settings: Settings, session: Session, bill_store: S3BillStore) -> TestClient:
    """A test client whose API uses the test database session and the moto bucket."""
    return make_client(test_settings, session, bill_store, PostgresBackend())


@pytest.fixture
def auth_headers(db_client, make_user):
    """Create an admin, log in through the API, return the Bearer header."""
    make_user("admin@example.com", "test-password-123")
    r = db_client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "test-password-123"},
    )
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def alembic_config(pg_url: str) -> Config:
    return alembic_cfg(pg_url)


@pytest.fixture
def client(db_client: TestClient, auth_headers: dict[str, str]) -> TestClient:
    """A signed-in test client: every request carries the admin's Bearer token."""
    db_client.headers.update(auth_headers)
    return db_client


# Keep in step with docker-compose.yml. The client's major version must match the server's.
ES_IMAGE = "docker.elastic.co/elasticsearch/elasticsearch:9.6.0"


@pytest.fixture(scope="session")
def es_url() -> Iterator[str]:
    """One throwaway Elasticsearch for the whole test run: single node, security off, 1 GB."""
    container = (
        ElasticSearchContainer(ES_IMAGE, mem_limit="1g")
        .with_env("discovery.type", "single-node")
        .with_env("ES_JAVA_OPTS", "-Xms512m -Xmx512m")
    )
    with container as es:
        yield f"http://{es.get_container_host_ip()}:{es.get_exposed_port(es.port)}"


@pytest.fixture
def sign_in(db_client: TestClient, make_user: Callable[..., User]) -> Callable[[], TestClient]:
    """For tests that move the clock: call sign_in() *inside* time_machine.travel(...).

    A token issued at the real time would look like it comes from the future after
    travelling back, and would be refused.
    """
    make_user("admin@example.com", "test-password-123")

    def _sign_in() -> TestClient:
        r = db_client.post(
            "/api/v1/auth/login",
            json={"email": "admin@example.com", "password": "test-password-123"},
        )
        db_client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
        return db_client

    return _sign_in


@pytest.fixture
def es_backend(es_url: str) -> ElasticsearchBackend:
    """Elasticsearch with an empty index: the index outlives the rolled-back test data."""
    es = Elasticsearch(es_url)
    recreate_index(es)
    return ElasticsearchBackend(es)


@pytest.fixture(params=["postgres", "elasticsearch"])
def search_client(
    request: pytest.FixtureRequest,
    test_settings: Settings,
    session: Session,
    bill_store: S3BillStore,
    make_user: Callable[..., User],
) -> TestClient:
    """A signed-in client, once per search backend: both must give the same answers."""
    backend: SearchBackend = (
        PostgresBackend()
        if request.param == "postgres"
        else request.getfixturevalue("es_backend")  # starts Elasticsearch only when needed
    )
    return signed_in(make_client(test_settings, session, bill_store, backend), make_user)


@pytest.fixture
def es_client(
    es_backend: ElasticsearchBackend,
    test_settings: Settings,
    session: Session,
    bill_store: S3BillStore,
    make_user: Callable[..., User],
) -> TestClient:
    """A signed-in client using Elasticsearch only."""
    return signed_in(make_client(test_settings, session, bill_store, es_backend), make_user)


@pytest.fixture
def client_with_dead_es(
    test_settings: Settings,
    session: Session,
    bill_store: S3BillStore,
    make_user: Callable[..., User],
) -> TestClient:
    """Elasticsearch that can't be reached: writes must still work."""
    dead = ElasticsearchBackend(Elasticsearch("http://localhost:1", request_timeout=1))
    return signed_in(make_client(test_settings, session, bill_store, dead), make_user)
