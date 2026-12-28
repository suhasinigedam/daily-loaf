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
