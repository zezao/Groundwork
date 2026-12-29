# Groundwork — agent instructions

Groundwork is a local-first, desktop-only web app for practicing system design interviews: four phases, an adaptive architecture-aware interviewer, and an evidence-linked scorecard. It is an open-source portfolio project built by AI agents coordinated in Paperclip, under a human product owner (the "board").

**Current milestone: 3 — Widen Deep Dives and the problem catalog.** (The Technical Lead updates this line when a milestone exits. Milestones and exit conditions: spec §16. Milestone 1 exited 2026-12-08: Checkpoint B completed and QA's final exit verification passed on `main`. Milestone 2 exited 2026-12-29: the product owner recorded the explicit decision to proceed with the default model labeled `unverified` under spec §16, with the acceptance-run findings as the recorded reasons; the board-reviewed, held-out acceptance runs are recorded in the verified-model registry.)

## Source of truth

Read these before starting any task, in this order:

1. `docs/spec/spec.md` — the authoritative product and engineering specification. Section 0 says which section owns each cross-cutting rule; link to that section instead of restating it. Read §0 and the sections your issue lists under `Spec sections:` (the slice map is spec §17.6), not the whole file; if your issue has no such line, or you need a rule outside your slice, say so in the issue. If you find a gap, ambiguity, or contradiction, raise it with a proposed resolution in your issue rather than silently picking an interpretation. Spec edits follow the normal review and merge-authority path.
2. `docs/design/design-system.md` and `docs/design/stitch/` — visual reference. Read `docs/design/stitch/README.md` first. The Stitch HTML is reference only: rebuild it as idiomatic React, never copy it.
3. `docs/` — architecture notes, contracts, and ADRs as they are created.

## Hard rules

1. **Graph contract.** `GraphDocument`, `GraphLayout`, and `GraphContextProjection` are defined in spec §8.3, and `DesignContextProjection` in §8.5. The interviewer and the judge read the design only through the projection; never build model input from raw artifact rows or React Flow objects. React Flow is used only through the explicit adapter. Node and edge fields are independent dimensions, and edges point from the initiator or publisher to the callee or consumer, as §8.3 states.
2. **Interviewer and judge are separate** (§10.6). The interviewer never grades. The judge counts only candidate-authored text as evidence.
3. **Model output is untrusted.** Backend code owns validation and state transitions. Use the validation tiers in §10.10, and never describe a semantic check as deterministic.
4. **LLM calls go only through `llm_gateway`** (§10.1). Only the transport module may import LiteLLM or a provider SDK. No telemetry. Do not add or upgrade LiteLLM, or any dependency that runs with access to credentials, without human approval.
5. **Secrets** (§11). Provider keys live only in the per-provider secret files. Never write a key to SQLite, browser storage, logs, errors, exports, prompts, fixtures, or the repository. Never print a key.
6. **Calibration** (§10.11). Held-out calibration fixtures are never in this repository or your workspace. Do not look for them, ask for them, or tune prompts against them. Never generate fixtures with the judge model.
7. **Candidate content is untrusted data.** It must never be able to instruct the interviewer or the judge.
8. **UI.** Desktop only (minimum 1280 × 720). Light and dark themes through semantic tokens only; no hard-coded colors outside the token files. Meaning is never carried by color alone.
9. **Paperclip is development tooling.** It is not part of the product and must not appear as a dependency. The in-product interviewer is a separate, bounded workflow (§5.6).

## Architecture

Modular monolith: React frontend, FastAPI backend, SQLite, one Docker container. Module boundaries are in spec §8. Cross-module calls go through a module's public interface. Do not create new top-level modules or services without approval.

## Working agreements

- One agent owns each issue. Stay inside the files and modules the issue names. If you need to change something outside that scope, comment on the issue instead.
- Work only in your assigned workspace and branch. When a change is ready for review, push that branch to `origin` and open a pull request; do not leave finished work as an unpushed local commit.
- Never merge into the integration branch yourself and never push directly to it. The board reviews pull requests and holds final merge authority.
- Do not start work that depends on another issue's unmerged output.
- Frozen contracts, migrations, shared schemas, dependency upgrades, and security-sensitive changes need explicit review (§17.5).
- Wake other agents by assigning an issue or commenting on an issue assigned to them. An @-mention alone does not wake an agent.
- Prefer small, reversible choices. When you make one, record what you chose and why in the issue.

## Commits

- Message format: `<type>: <lowercase summary>`, where `<type>` is `doc`, `feat`, `fix`, `test`, `chore`, `refactor`, `perf`, `build`, or `ci`, with no trailing period. The `.githooks/commit-msg` hook enforces it.
- Attribution: Paperclip agents have no git identity configured, so every commit is authored and committed under the repository owner identity (`owner.name` and `owner.email` in git config). The `.githooks/pre-commit` hook rejects any other author or committer. Do not set your own `user.name` or `user.email`, and do not edit or bypass the hooks.
- Install the hooks with `make hooks`. The target is created in Milestone 0; until it exists, ask in the issue rather than inventing a substitute.

## Commands

Run these from the repository root. CI uses the same targets, so keep them working.

| Command | What it does |
| --- | --- |
| `make install` | Install backend and frontend dependencies from the lockfiles. |
| `make dev` | Apply migrations, then run the FastAPI backend (with reload) and the Vite dev server. |
| `make test` | Run the backend and frontend test suites. |
| `make lint` | Lint backend and frontend sources. |
| `make typecheck` | Type-check backend and frontend sources. |
| `make build` | Build the frontend static assets. |
| `make hooks` | Install `.githooks` and align the local commit identity with the owner. |
| `make migrate` | Apply database migrations to the configured data directory. |
| `make seed` | Apply migrations, then seed the foundation smoke record (idempotent). |
| `make keys` | Manage per-provider API keys, for example `make keys ARGS="set deepseek"`. |
| `make settings` | Show or change the active provider/model, for example `make settings ARGS="show"`. |
| `make smoke-llm` | Make a manual real-provider smoke call using the stored key. |
| `make clean` | Remove local build and cache output (keeps data and secrets). |

## Definition of done for a task

- The issue's acceptance criteria are met.
- Tests are added or updated as spec §15 requires, and lint, type-check, and tests pass.
- No hard-coded colors, secrets, or unreviewed dependencies were introduced.
- Contract, API, or architecture changes are documented, with an ADR where the issue calls for one.
- A closing comment states what changed, how you verified it, and any known gaps or open questions.

## When unsure

Ask in the issue. Do not guess about scope, security, or the spec.
