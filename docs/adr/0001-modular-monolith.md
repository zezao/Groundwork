# 0001 — Modular monolith

- Status: Accepted (Milestone 0)
- Date: 2026-12-05

## Context

Groundwork is a local-first, single-user desktop-only app. It must run in one
Docker container on loopback, with SQLite and per-provider secret files on
host-mounted volumes (spec §7, §13). The backend serves both the JSON API and
the built frontend.

## Decision

Build the backend as one FastAPI application with explicit module boundaries
matching spec §8: `catalog`, `sessions`, `artifacts`, `graph`, `interview`,
`deep_dives`, `evaluation`, `llm_gateway`, `settings`, `secrets`,
`calibration`, and `exports`. Cross-module calls go through each module's
public interface. No separate database, cache, broker, or worker service.

## Consequences

- Deployment stays simple and local.
- Module boundaries must be enforced by imports and tests, not by process
  separation.
- The LLM gateway alone may import LiteLLM or a provider SDK.
- A future departure from the monolith is itself an ADR and a human approval
  gate (spec §17.5).
