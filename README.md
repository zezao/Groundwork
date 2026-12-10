# Groundwork

[![CI](https://github.com/zezao/Groundwork/actions/workflows/ci.yml/badge.svg)](https://github.com/zezao/Groundwork/actions/workflows/ci.yml)

Practice system design interviews against an interviewer that reads your actual design.

Groundwork is a local-first, bring-your-own-key web app. You work through a problem in four phases (scoping, entities and API, high-level design, evaluation). Along the way an adaptive interviewer asks follow-up questions grounded in the architecture you drew, and at the end you get a scorecard where every judgment links back to evidence in your own work.

> **Status: pre-alpha.** The specification (v3.11) and design are complete; implementation is starting. There is nothing to run yet.

## Portfolio scope

The portfolio deliverable is **Milestones 0–2** of the specification: a complete URL Shortener session — scoping, entities and API, architecture canvas, a minimal adaptive Deep Dive, submission review, and an evidence-anchored scorecard — running on a real provider (the key is stored and the model is chosen through a small CLI; there is no Settings screen until Milestone 4), with the evaluation either calibrated or explicitly labeled `unverified`. Automated tests use a mocked LLM. The remaining milestones (the full three-problem catalog, export/restore, settings, hardening) are V1 roadmap, not acceptance criteria for the portfolio demo.

## How it works

- **Structured work, not a chat.** Requirements, entities, APIs, and an architecture canvas are first-class artifacts. The interviewer and the judge read those artifacts, not a transcript alone.
- **Deterministic where it can be.** Gates, validation, persistence, state transitions, and evidence anchoring are ordinary code. A model is used only where judgment is needed, and its output is treated as untrusted.
- **Measured judge.** The evaluator is checked against hand-written calibration designs, and every scorecard names the evaluating model and whether it has been verified against that set — `verified` or `unverified` — so a result is never presented as more authoritative than it is.
- **Local and private.** Everything runs in one Docker container on your machine. You bring your own API key for the provider you choose; content is sent only to that provider, and only when you use an LLM feature.
- **Desktop only**, with light and dark themes.
- **Single-user by design.** No accounts, no hosted backend, no telemetry.

## How this repository is built

Groundwork is built spec-first by AI agents coordinated in [Paperclip](https://github.com/paperclipai/paperclip), with a human owner approving plans, contracts, and merges. The specification is the single source of truth, and the experiment is how far a written spec can carry an agent team. That experiment is itself part of the portfolio: coordination cost is a measured variable, and the team is kept as small as the work allows.

## Continuous integration

Every pull request, and every push to `main`, runs the GitHub Actions workflow in `.github/workflows/ci.yml`. It installs from the lockfiles and runs the same Make targets as local development: `make lint`, `make typecheck`, `make test`, `make build`, and `make calibration-check`. The test suite includes the OpenAPI snapshot drift check and the golden-file projection check, and no real provider calls run in CI (spec §15, §10.11).

## Repository layout

| Path | What it is |
|---|---|
| `docs/spec/spec.md` | The product and engineering specification (v3.11) |
| `docs/design/` | Design system and Stitch reference screens (light and dark) |
| `docs/walkthrough/` | Walkthrough material for Milestone 0 contract checks; seed for the URL Shortener calibration fixtures |
| `docs/deferred-static-analysis.md` | Static analysis deferred from V1, with permanent non-goals |
| `AGENTS.md` | Instructions for AI agents working in this repository |

## Running it

Prerequisites: Docker (for the container), or `uv`, `pnpm`, and Node for local
development.

```sh
# Single container (loopback only, persistent data and secret volumes)
docker compose up --build

# Local development (backend on :8000, Vite on :5173)
make install
make hooks   # after configuring owner.name and owner.email
make dev

# Provider key and model selection (no Settings screen until Milestone 4)
# deepseek-flash is the suggested registry model; deepseek-chat stays selectable as legacy.
make keys ARGS="set deepseek"          # hidden prompt, or append --stdin
make settings ARGS="set-active deepseek deepseek-flash"
make smoke-llm                          # one live gateway call
make smoke-clarification                # one live grounded Phase 1 question
make smoke-deep-dive                    # one live Deep Dive probe and follow-up
make counters                           # durable per-rule and normalization counts
make conformance                        # manual real-provider interviewer conformance run
```

`make counters` is read-only and counts only. `make conformance` writes a
versioned JSON and Markdown report under `calibration/reports/`; it is a manual
real-provider run and is never part of CI. See `calibration/README.md`.

The application is served at http://127.0.0.1:8000 (container) or
http://127.0.0.1:5173 (dev). `GET /api/health` reports liveness only. Data is
stored in `./data`; provider keys are stored one file per provider under
`./secrets/providers/`. Neither is committed. Keys are never written to
SQLite, logs, exports, or prompts; `make smoke-llm` prints the provider, model,
endpoint, and answer but never the key. See `docs/security-and-privacy.md`.

## License

To be decided before the first public release.