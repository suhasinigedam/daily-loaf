from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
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


@pytest.fixture
def db_client(test_settings: Settings, session: Session, bill_store: S3BillStore) -> TestClient:
    """A test client whose API uses the test database session and the moto bucket."""
    app = create_app(test_settings, bill_store=bill_store)
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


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
