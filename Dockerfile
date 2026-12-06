# syntax=docker/dockerfile:1

# --- Frontend build ---------------------------------------------------------
FROM node:22-slim AS frontend
RUN npm install --global pnpm@9
WORKDIR /app/frontend
COPY frontend/package.json frontend/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY frontend/ ./
RUN pnpm build

# --- Backend runtime --------------------------------------------------------
FROM python:3.12-slim AS runtime
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

RUN pip install --no-cache-dir uv==0.13.12

WORKDIR /app
COPY pyproject.toml uv.lock README.md alembic.ini ./
COPY backend ./backend
RUN uv sync --frozen --no-dev

COPY --from=frontend /app/frontend/dist ./frontend/dist
COPY docker/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

ENV PATH="/app/.venv/bin:${PATH}" \
    GROUNDWORK_DATA_DIR=/app/data \
    GROUNDWORK_SECRETS_DIR=/app/secrets

EXPOSE 8000
ENTRYPOINT ["entrypoint.sh"]
