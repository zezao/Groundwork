#!/bin/sh
# Container entrypoint: migrate the persisted database, then serve the app.
# Host exposure is loopback-only through docker-compose, so the container binds
# all interfaces internally while the host publishes 127.0.0.1 only (spec §13).
set -eu

alembic upgrade head
exec uvicorn groundwork.main:app --host 0.0.0.0 --port 8000
