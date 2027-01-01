# Daily Loaf backend

FastAPI + SQLAlchemy + Postgres. Bills are PDFs (WeasyPrint) kept in a private S3 bucket.

## Run locally

```bash
docker compose up -d db s3 s3-init search   # from the repo root
cp .env.example .env                         # then set JWT_SECRET (32+ random characters)
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:create_app --factory --reload
```

## Search

`GET /api/v1/search` has two backends with the same answers (the tests in
`tests/search/test_search_contract.py` run against both):

- **Postgres** (`SEARCH_BACKEND=postgres`, the default): reads the tables with `ILIKE`.
  Deployed environments use this one: no extra service to run or pay for.
- **Elasticsearch** (`SEARCH_BACKEND=elasticsearch`, `ELASTICSEARCH_URL=http://localhost:9200`):
  typo tolerance ("ahsa" finds "Asha"), relevance ranking and highlighting.

Search locally with Elasticsearch:

```bash
docker compose up -d search          # from the repo root
uv run python -m app.search.reindex  # copy what is already in the database into the index
```

After that, every change to a customer or order is indexed right after it is saved.
If Elasticsearch is down, saving still works (a `search_sync_failed` warning is logged);
run the reindex command, or `POST /api/v1/search/reindex`, to catch up.

## Tests

```bash
uv run pytest
```

### PDF bills on macOS

WeasyPrint needs Pango: `brew install pango`.

macOS removes `DYLD_*` variables from anything started through `/bin/sh` or `uv`, so
`uv run ...` can't find Homebrew's libraries. The PDF tests then **skip** with a
message, and issuing a bill on the local server fails. To include PDFs, start Python
directly:

```bash
export DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib
.venv/bin/python -m pytest
.venv/bin/python -m uvicorn app.main:create_app --factory --reload
```

On Linux (CI, Lambda) nothing extra is needed beyond the system packages in
`.github/workflows/backend.yml`.
