from fastapi import FastAPI

from app.api.errors import install_error_handlers
from app.api.middleware import RequestIdMiddleware
from app.api.routes import (
    adjustments,
    auth,
    customers,
    dashboard,
    health,
    me,
    orders,
    payments,
    products,
    search,
    statements,
)
from app.config import Settings
from app.db import make_session_factory
from app.logging_config import configure_logging
from app.search.base import SearchBackend
from app.search.factory import make_search_backend
from app.storage import BillStore, make_bill_store


def create_app(
    settings: Settings | None = None,
    bill_store: BillStore | None = None,
    search_backend: SearchBackend | None = None,
) -> FastAPI:
    settings = settings or Settings()
    configure_logging(settings.log_level)

    app = FastAPI(title="Daily Loaf API", version="0.1.0")
    app.state.settings = settings
    app.state.session_factory = make_session_factory(settings.database_url)
    # Tests pass a store backed by moto; the real app talks to S3 (or the local moto server).
    app.state.bill_store = bill_store or make_bill_store(settings)
    # Elasticsearch locally, Postgres on AWS; tests pass the one they want.
    app.state.search = search_backend or make_search_backend(settings)
    app.add_middleware(RequestIdMiddleware)
    install_error_handlers(app)
    app.include_router(health.router, prefix="/api/v1")
    app.include_router(me.router, prefix="/api/v1")
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(customers.router, prefix="/api/v1")
    app.include_router(products.router, prefix="/api/v1")
    app.include_router(orders.router, prefix="/api/v1")
    app.include_router(payments.router, prefix="/api/v1")
    app.include_router(adjustments.router, prefix="/api/v1")
    app.include_router(statements.router, prefix="/api/v1")
    app.include_router(dashboard.router, prefix="/api/v1")
    app.include_router(search.router, prefix="/api/v1")
    return app
