"""Search customers and orders, with counts for the filters. Login required."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import SearchDep, SessionDep, UserDep
from app.schemas.search import SearchQuery, SearchResult

router = APIRouter(prefix="/search", tags=["search"])


@router.get("")
def search(
    query: Annotated[SearchQuery, Query()], session: SessionDep, user: UserDep, backend: SearchDep
) -> SearchResult:
    return backend.search(session, query)


@router.post("/reindex")
def reindex(session: SessionDep, user: UserDep, backend: SearchDep) -> dict[str, int]:
    """Rebuild the index from the database, e.g. after Elasticsearch was down."""
    return {"indexed": backend.rebuild(session)}
