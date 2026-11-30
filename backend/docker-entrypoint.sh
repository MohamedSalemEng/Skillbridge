#!/bin/sh
set -e
# Build or update the schema, optionally load demo data, then start the API.
alembic upgrade head
if [ "${SEED_DEMO:-1}" = "1" ]; then
  python -m app.seed
fi
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
