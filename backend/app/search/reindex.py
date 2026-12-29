"""Rebuild the search index from the database: python -m app.search.reindex"""

from app.config import Settings
from app.db import make_session_factory
from app.search.factory import make_search_backend


def main() -> None:
    settings = Settings()
    backend = make_search_backend(settings)
    with make_session_factory(settings.database_url)() as session:
        print(f"Indexed {backend.rebuild(session)} documents")  # noqa: T201


if __name__ == "__main__":
    main()
