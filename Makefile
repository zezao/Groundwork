SHELL := /bin/bash

# Stitch reference renderer (see docs/design/stitch/README.md).
# Override the disposable cache with `make stitch-screens STITCH_RENDER_CACHE=/tmp/x`.
STITCH_PLAYWRIGHT_VERSION := 1.65.2
STITCH_RENDER_CACHE ?= $(HOME)/.cache/groundwork/stitch-render
README_MEDIA_WORKDIR ?= $(CURDIR)/.readme-media

.PHONY: install dev test lint typecheck build stitch-screens readme-media hooks migrate seed keys settings smoke-llm smoke-clarification smoke-deep-dive calibration calibration-check calibration-judge counters conformance clean

install: ## Install backend and frontend dependencies from the lockfiles.
	uv sync --frozen
	pnpm --dir frontend install --frozen-lockfile

dev: ## Run migrations, the FastAPI backend (reload), and the Vite dev server.
	./scripts/dev.sh

test: ## Run backend and frontend test suites.
	uv run pytest
	pnpm --dir frontend test

lint: ## Lint backend and frontend sources.
	uv run ruff check backend scripts
	pnpm --dir frontend run lint

typecheck: ## Type-check backend and frontend sources.
	uv run mypy backend/src
	pnpm --dir frontend run typecheck

build: ## Build the frontend static assets.
	pnpm --dir frontend run build

stitch-screens: ## Regenerate the Stitch reference PNGs from their code.html (pinned Playwright).
	npm install --prefix $(STITCH_RENDER_CACHE) --no-save --no-package-lock --no-audit --no-fund playwright@$(STITCH_PLAYWRIGHT_VERSION)
	PLAYWRIGHT_BROWSERS_PATH=$(STITCH_RENDER_CACHE)/browsers node $(STITCH_RENDER_CACHE)/node_modules/playwright/cli.js install chromium
	PLAYWRIGHT_MODULE=$(STITCH_RENDER_CACHE)/node_modules/playwright PLAYWRIGHT_BROWSERS_PATH=$(STITCH_RENDER_CACHE)/browsers node scripts/render_stitch_screens.mjs $(ARGS)

readme-media: ## Regenerate README screenshots and the hero GIF from the real app.
	npm install --prefix $(STITCH_RENDER_CACHE) --no-save --no-package-lock --no-audit --no-fund playwright@$(STITCH_PLAYWRIGHT_VERSION)
	PLAYWRIGHT_BROWSERS_PATH=$(STITCH_RENDER_CACHE)/browsers node $(STITCH_RENDER_CACHE)/node_modules/playwright/cli.js install chromium
	uv run python scripts/readme_media_seed.py --workdir $(README_MEDIA_WORKDIR)
	PLAYWRIGHT_MODULE=$(STITCH_RENDER_CACHE)/node_modules/playwright PLAYWRIGHT_BROWSERS_PATH=$(STITCH_RENDER_CACHE)/browsers node scripts/readme_media.mjs --workdir $(README_MEDIA_WORKDIR)

hooks: ## Install .githooks and align the local identity with the owner.
	./scripts/install-hooks.sh

migrate: ## Apply database migrations to the configured data directory.
	uv run alembic upgrade head

seed: migrate ## Seed the foundation smoke record (idempotent).
	uv run python -m groundwork.seed

keys: ## Manage per-provider API keys, for example ARGS="set deepseek".
	uv run python -m groundwork.cli.keys $(ARGS)

settings: migrate ## Show or change the active provider/model (ARGS="show").
	uv run python -m groundwork.cli.settings $(ARGS)

smoke-llm: migrate ## Manual real-provider smoke call using the stored key.
	uv run python -m groundwork.cli.smoke_llm

smoke-clarification: migrate ## Manual real-provider Phase 1 clarification smoke.
	uv run python -m groundwork.cli.smoke_clarification

smoke-deep-dive: migrate ## Manual real-provider Deep Dive probe and follow-up smoke.
	uv run python -m groundwork.cli.smoke_deep_dive

calibration: ## Run the calibration fixture CLI (ARGS="validate|convert|check|counters|conformance ...").
	uv run calibration $(ARGS)

calibration-check: ## Validate and convert fixtures offline (no provider calls).
	uv run calibration check

calibration-judge: migrate ## Run the URL Shortener judge calibration suite (real provider; manual).
	uv run calibration judge $(ARGS)

counters: migrate ## Print durable per-rule rejection and per-operation normalization counts.
	uv run calibration counters

conformance: migrate ## Run the small URL Shortener interviewer conformance suite (real provider; manual).
	uv run calibration conformance $(ARGS)

clean: ## Remove local build and cache output (keeps data and secrets).
	rm -rf frontend/dist .pytest_cache .mypy_cache .ruff_cache
	find backend -type d -name __pycache__ -prune -exec rm -rf {} +
