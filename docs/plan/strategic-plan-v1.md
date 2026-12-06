# Groundwork — Strategic Plan v1

| | |
|---|---|
| **Status** | Draft for board review and approval |
| **Date** | December 6, 2026 |
| **Author** | Technical Lead (CEO) |
| **Scope** | Milestones 0–2: the portfolio deliverable |
| **Authoritative sources** | `docs/spec/spec.md` v3.11, `AGENTS.md`, `docs/design/`, `docs/walkthrough/`, `docs/deferred-static-analysis.md` |
| **Approval requested** | This plan, the Milestone 0 issue list (§5), the hire and budget proposal (§3), and the open decisions in §8.3–§8.5 |

This is a planning document. No implementation code has been written and no issues have been created in Paperclip. On approval I will create the Milestone 0 issues and start work; I will not start before then.

---

## 1. Executive summary

Groundwork's portfolio deliverable is the URL Shortener vertical slice on a real provider, followed by real judge evaluation and a calibration result labeled `verified` or `unverified` (spec §16).

The plan is:

1. **Freeze the narrow contracts first, as one reviewable package.** Artifact schemas, `GraphDocument` / `GraphLayout` / `GraphContextProjection`, `DesignContextProjection` plus its golden file, excerpt normalization, the revision snapshot payload, judge input/output, and probe/turn schemas are agreed before user-facing implementation is parallelized. This is the seam that everything else depends on (§8.2, §8.3, §8.5, §16, §17.2).
2. **Build a thin vertical slice, not infrastructure-first.** Milestone 1 runs the real provider for clarification and Deep Dives, keeps automated tests on a mocked gateway, and shows a mocked evaluation so the whole loop is visible. Milestone 2 replaces the mocked evaluation with the real `evaluate_revision` and calibrates it.
3. **Start board decisions early, because they are the true bottleneck.** URL Shortener problem content, fixture acceptance, Checkpoint B, and the acceptance calibration run remain board dependencies. The early workload probe is waived (§4.5), and the technical lead or agents draft the calibration fixtures for board acceptance under §10.11.
4. **Keep the team at the spec's recommended minimum.** Technical Lead, Frontend Engineer, Backend Engineer, QA/Reviewer. No CTO layer, no specialists.

Target delivery: **6–8 weeks from approval**, contingent on the human deliverables in §4. That is a portfolio-scale vertical slice in weeks, not months. The main risk to the schedule is not engineering; it is the human-authored problem content and the board's timely fixture acceptance (§8.4, G-1).

---

## 2. Scope and definition of done

### 2.1 In scope for Milestones 0–2

- One Docker container; persistent data and secrets volumes; health endpoint; desktop 1280 × 720.
- Light and dark themes, theme switcher, design tokens, shared component foundation.
- URL Shortener catalog entry and session creation.
- Phase 1 requirements and grounded clarification; Phase 2 entities and API; Phase 3 architecture canvas with deterministic graph gate; a deliberately minimal but real adaptive Deep Dive on the Standard profile.
- Submission review and explicit confirmation; immutable revision with both hashes; stale-evaluation behavior.
- Evidence-anchored scorecard with criteria, statuses, evidence, and static findings; no aggregate score.
- A real provider (DeepSeek by default) for clarification and Deep Dives from Milestone 1; key stored through the key-store CLI and provider/model chosen through the settings CLI.
- A real judge in Milestone 2, a calibration report for the URL Shortener fixtures, and a `verified`/`unverified` label.
- Contract-representability and tier-1/tier-2 "read as written" checks over `docs/walkthrough/`.

### 2.2 Out of scope for Milestones 0–2 (roadmap)

- The full three-problem catalog (Milestone 3–4).
- The Settings screen, multi-provider management, Custom entry UI (Milestone 4).
- Attempt history, timer persistence, JSON export/restore (Milestone 4).
- Full interviewer conformance suite, hardening, security review, docs polish (Milestone 3–5).
- Aggregate numeric score (out of V1 entirely).

### 2.3 What "done" looks like at Milestone 2 exit

A person can, on one machine:

1. Start the container and open the themed app.
2. Create a URL Shortener session and complete Phases 1–3.
3. Run a real Deep Dive on DeepSeek, answer, see a contextual follow-up, edit the architecture, and finish.
4. Submit through review and confirmation, creating an immutable revision.
5. Receive a real, evidence-anchored scorecard that names the evaluator and its calibration label.
6. Edit the session and see the previous evaluation become `STALE` without changing its revision.

Plus: a calibration report exists for the URL Shortener fixtures, and the scorecard either says `verified` or the board has recorded a reasoned decision to ship `unverified`.

---

## 3. Team and budget

### 3.1 Team shape

The spec's recommended initial team is already the smallest team that can execute this slice (§17.1). I propose exactly that team and no additions.

| Role | Proposed owner | Responsibility | Hire timing |
|---|---|---|---|
| Technical Lead (CEO) | Existing agent | Decompose milestones, own the contract package, architecture and ADRs, coordinate integration, review, board interface | Already in place |
| Backend Engineer | To hire | FastAPI modules, SQLite, artifacts/graph persistence, Deep Dive orchestration, LLM gateway and LiteLLM transport, key store, calibration runner | At plan approval (Milestone 0) |
| Frontend Engineer | To hire | React/Vite application, Stitch implementation, artifact editors, React Flow canvas, Deep Dive panel, theme, frontend tests | At plan approval (Milestone 0) |
| QA / Reviewer | To hire | Test plans, contract/security review, adversarial and regression tests, acceptance verification | At Milestone 1 start |

Hiring is a board approval gate (§17.5). I am not hiring anyone now. Every hire keeps a monthly budget; Paperclip warns at 80% and pauses at 100%.

### 3.2 Proposed monthly budgets

These are provisional caps, not forecasts. They are set to be conservative for a portfolio project and can be adjusted on measured spend. Assumes usage-based model pricing; the board can raise or lower any cap.

| Role | Monthly budget (USD) | Rationale |
|---|---|---|
| Technical Lead | $250 | Orchestration, contract package authoring, reviews, board interaction |
| Backend Engineer | $200 | Largest implementation surface: contracts, gateway, orchestration, evaluation |
| Frontend Engineer | $150 | Workbench, canvas, editors, theme |
| QA / Reviewer | $100 | Starts at Milestone 1; focused review and test work |
| **Total** | **$700 / month** | Approx. $1,000–$1,400 across a 6–8 week run |

### 3.3 Governance and working rules

- One agent owns each issue; no concurrent edits to the same files (§17.2).
- Isolated workspaces per issue; the board holds merge authority. No agent merges to the integration branch without explicit authorization.
- At most **three issues awaiting board review** at a time; closely related work is batched into one issue and one review (§17.2).
- Migrations, shared schemas, API contracts, dependency upgrades, and security-sensitive changes require explicit review (§17.5).
- The contract package is one issue, one owner, one review; it is merged before parallel frontend/backend work depends on it.
- The Technical Lead opens issues only as fast as the board can review them.

---

## 4. Delivery plan and critical path

### 4.1 Milestone 0 — Narrow foundation and frozen contracts

Workstreams, in parallel where files do not overlap:

- **Foundation (Backend):** source layout, dev commands, `make hooks`, Docker Compose, persistent volumes, SQLite + migrations, health endpoint, module skeletons.
- **Contract package (Technical Lead):** all narrow contracts and the contract-representability test over `docs/walkthrough/example.md`.
- **Gateway and key store (Backend):** provider registry with DeepSeek, capability tiers, pinned LiteLLM transport, per-provider secret files, CLIs, real DeepSeek smoke call.
- **Themed shell (Frontend):** design tokens for both themes, theme switcher, shared components, application shell.
- **Walkthrough checks (Backend):** tier-1/tier-2 "read as written" tests and evidence-anchoring tests over the walkthrough material.

**Exit condition (§16):** a local user can start the single-container app, open the themed shell, and persist a basic record across restarts; a CLI smoke call reaches DeepSeek using a stored key; the narrow contracts are frozen and represent the walkthrough material; the `DesignContextProjection` golden file matches; the read-as-written checks pass in the test suite; fixture authoring is under way.

### 4.2 Milestone 1 — URL Shortener vertical slice

- Catalog and session creation; Phase 1 requirements and clarifications.
- Phase 2 entities and API.
- Phase 3 React Flow canvas, role-first palette, Selection Inspector, edge legend, graph gate.
- Deliberately minimal Deep Dive on URL Shortener: context builder, probe selection, real provider, persistence, budgets, idempotency, validation, recovery, workbench panel.
- Submission review, immutable revision with both hashes, static findings, mocked evaluation, scorecard with stale variant.
- Tier-2 counters and a first small conformance run on the real provider.
- Board runs **Checkpoint B** at exit (§16.1).

**Exit condition:** a candidate completes the full URL Shortener loop with real clarification and Deep Dive and a mocked scorecard; one human has completed Checkpoint B and its findings, including the first real-provider tier-2 rejection rate, are recorded.

### 4.3 Milestone 2 — Judge calibration spike (overlaps Milestone 1)

Can begin once the narrow contracts are frozen and the URL Shortener fixture draft exists in human-readable form (agent-drafted or board-authored; the board records acceptance under §10.11). It does not wait for Milestone 1 exit.

- URL Shortener rubric, criteria, and judge prompt (agent-drafted, board-approved).
- Headless `evaluate_revision` with schema validation, one repair, evidence anchoring, static-findings merge.
- Calibration runner, report format, verified-model registry.
- ADR 0006: one judge call versus one per dimension, decided from measured results.
- Wire real evaluation into the scorecard and show the registry label.
- Board runs the **acceptance calibration run**. A held-out fixture, if the board authors one, stays outside the repository; with no held-out fixture the report states so and the result is `unverified` (§10.11).

**Exit condition:** the calibration report meets the §10.11 gates, or the board records an explicit, reasoned decision to ship that model `unverified`. The running app evaluates a URL Shortener session on the real provider end to end and shows the label.

### 4.4 Timeline (target)

| Window | Work | Human dependency |
|---|---|---|
| Before week 1 | Board approves plan, M0 issues, hires, budgets, and open decisions | Board |
| Week 1 | M0 foundation, contract package, themed shell start; gateway starts after foundation | — |
| Week 2 | Gateway, key store, walkthrough checks; contract package review; M0 exit review | Board reviews contract package |
| Weeks 1–3 (parallel) | URL Shortener problem content; fixture drafting begins (technical lead or agents); H-1 waiver recorded | Board for problem content and the waiver |
| Weeks 3–5/6 | Milestone 1 vertical slice | Checkpoint B at M1 exit |
| Weeks 3–6/7 (overlap) | Milestone 2 calibration and real evaluation | Board fixture acceptance; acceptance run |
| Weeks 6–8 | M1/M2 exit reviews, label decision, demo | Board decisions |

**Total: 6–8 weeks from approval**, assuming problem content and fixture acceptance arrive on the week-1-to-week-6 window. If problem content or fixture acceptance slips, the schedule slips one-for-one; engineering is not the critical path.

### 4.5 Board dependencies and acceptance decisions

| ID | Board task | Needed by | Notes |
|---|---|---|---|
| H-1 | ~~Early workload probe~~ — **waived by the board on 2026-12-06** | — | `docs/walkthrough/workload-probe.md` records the waiver and the agent-derived provisional §6.8 defaults. No agent ran the probe; Checkpoint B still revisits the workload question. |
| H-2 | Author/approve the URL Shortener problem definition, knowledge profile, rubric, and reference solution | Before M1 Deep Dives and M2 rubric | See G-1 in §8.4; this is the biggest schedule risk |
| H-3 | Accept the agent-drafted URL Shortener calibration fixtures: review the draft to preserve `verified`, or accept without review to cap the set at `unverified` | Draft by M2 start; acceptance by the acceptance run | Technical lead or agents draft the human-readable fixtures (§10.11). Any held-out fixture stays outside the repo and every agent workspace; no held-out fixture means the report says so and the result is `unverified`. |
| H-4 | Review `docs/walkthrough/` against the real profile (facts, concern IDs, stress-scenario values) | Before contract golden is finalized | Walkthrough README requires this alignment |
| H-5 | Provide the repository owner name/email used by `make hooks` | M0 foundation | AGENTS.md forbids agents inventing git identity |
| H-6 | Approve ADR 0005 (LiteLLM pin), the calibration report, and the final `verified`/`unverified` decision | M0 and M2 exits | §17.5 approval gates |
| H-7 | Run Checkpoint B and the acceptance calibration run | M1/M2 exit | Never delegated |

---

## 5. Milestone 0 issue list (for approval)

Six agent issues. One owner each. Sequenced so no two agents edit the same files concurrently, and no more than three are awaiting board review at once. These are proposals; I will create them only after approval.

### M0-1 — Foundation, dev commands, container, and persistence baseline

- **Owner:** Backend Engineer
- **Depends on:** none
- **Spec sections:** §7, §8.4, §13, §17.4, §16 (Milestone 0). Note: §17.6 has no foundation slice; see G-2.
- **Scope:** Source layout (`backend/`, `frontend/`, `calibration/`, `scripts/`, `docs/`, root `Makefile`, `Dockerfile`, `docker-compose.yml`); install/dev/test/lint/type-check/build/hooks/migrate targets; `make hooks` installs `.githooks/` and preserves the configured repository owner identity; Docker Compose runs the single app container with persistent data and secrets volumes and loopback bind; SQLite with WAL, foreign keys, Alembic baseline, settings table, and one smoke record; FastAPI module skeletons matching §8; health endpoint; ADR and doc skeleton.
- **Acceptance:** `make install` and `make dev` start the app; the container builds and serves the built frontend; a smoke record survives a restart; `make test` passes; `make hooks` works; no secrets in the repository; health returns success without sensitive configuration.
- **Review:** board (container, hooks, dependency choices) and later QA.

### M0-2 — Contract package (frozen narrow V1 contracts)

- **Owner:** Technical Lead
- **Depends on:** none (starts immediately; uses the spec and walkthrough)
- **Spec sections:** §8 (all), §9, §10.10 (anchoring, normalization), §15 (graph, hash, projection, contracts)
- **Scope:** Pydantic schemas and aligned TypeScript types for artifact schemas (including priority, structured NFR fields, and optional `supports_requirement_ids`), `GraphDocument` / `GraphLayout` / `GraphContextProjection`, `DesignContextProjection`, the revision snapshot payload, judge input/output including the generic `StaticFinding` container, and probe/turn schemas; the versioned excerpt-normalization function; canonical JSON and dual-hash contract; the `DesignContextProjection` golden file for `docs/walkthrough/example.md`; contract-representability tests; ADRs 0001–0004.
- **Acceptance:** every contract validates the walkthrough material without special cases; the golden file matches and CI fails on an unversioned change; unknown fields are rejected; node/edge field independence is tested; the projection excludes rubric, layout, icon, viewport, and selection state; contract versions and hashing are documented.
- **Review:** board and QA (contracts are a §17.5 gate).

### M0-3 — Walkthrough read-as-written and anchoring verification

- **Owner:** Backend Engineer (QA reviews once hired)
- **Depends on:** M0-2
- **Spec sections:** §8.5, §10.10, §15 (projection, contracts, deep dives), §4 (Adaptive Deep Dives and validation)
- **Scope:** A test harness that reads the probes, candidate answer, and scorecard evidence from `docs/walkthrough/walkthrough.md`; tier-1/tier-2 checks as written (one question, no verdict vocabulary, allowed quantities only, no expected-consideration overlap, artifact references exist); evidence-anchoring tests over `example.md`; unit tests for the four V1 static finding kinds against `example.md`; a written list of any convention invented while encoding the material (feeds our gap list).
- **Acceptance:** all read-as-written checks pass in the continuous suite, not as a one-time gate; no special-case code; every scorecard excerpt resolves verbatim under normalization; static findings match the walkthrough's expectations exactly.
- **Review:** board and QA.

### M0-4 — LLM gateway, provider registry, and LiteLLM transport

- **Owner:** Backend Engineer
- **Depends on:** M0-1; M0-2 for typed operation results
- **Spec sections:** §7, §10.1, §10.9, §11, §13, §15 (gateway, credentials)
- **Scope:** `llm_gateway` with named operations (`answer_clarification`, `generate_deep_dive_probe`, `continue_deep_dive`, `evaluate_revision`) returning validated Pydantic objects; `ModelTransport` interface; only the transport imports LiteLLM or a provider SDK; provider registry with DeepSeek and a Custom entry; capability tiers A/B/C; deterministic pre-parse normalization; one constrained repair; error normalization; timeouts and bounded retries; LiteLLM exact-pinned in a hash-verified lockfile; ADR 0005; import-boundary, egress, telemetry-off, and error-sanitization tests.
- **Acceptance:** contract tests for all three tiers including blank, malformed, fenced, wrapped, two-object, and no-object payloads; normalization never consumes the repair attempt; egress test contacts only the configured provider host; no key or prompt content is logged; ADR 0005 is board-approved before the pin is merged.
- **Review:** board (dependency/supply chain), QA.

### M0-5 — Per-provider key store, settings CLI, and real DeepSeek smoke call

- **Owner:** Backend Engineer
- **Depends on:** M0-1, M0-4
- **Spec sections:** §7, §10.1, §9 (evaluation metadata read-only), §11, §13, §15 (gateway, credentials)
- **Scope:** `secrets` module writing `<secrets_dir>/providers/<provider_id>.json` with a schema version and `api_key`; atomic replacement, `0700`/`0600` where supported, provider-ID validation including path traversal; per-call credential passing; `settings` module persisting active provider/model, optional evaluation-model override, and per-provider base URLs in SQLite, with configured status derived from the files; key-store and settings CLIs; a `smoke` CLI operation that calls DeepSeek; canary-key tests.
- **Acceptance:** the canary key appears in no SQLite table, log, exception, API response, export, revision, evaluation payload, prompt, or process environment; a failed write cannot truncate a prior key; deleting one provider leaves others intact; the smoke call reaches DeepSeek and never prints the key.
- **Review:** board (secrets) and QA.

### M0-6 — Design tokens, theme switcher, and application shell

- **Owner:** Frontend Engineer
- **Depends on:** M0-1
- **Spec sections:** §6 (all), §7 (frontend), §15 (frontend theme), plus `docs/design/design-system.md` and the matching Stitch screens. Note: the §17.6 "Workbench and canvas UI" slice is labeled Milestone 1, but M0 explicitly includes the theme and shell; see G-2.
- **Scope:** semantic CSS variables for both themes from the design-system YAML, mapped through Tailwind; self-hosted Space Grotesk, Commissioner, and Space Mono; theme switcher in the header; OS-follow on first load; localStorage with safe fallback; pre-paint application so the wrong theme never flashes; shared Badge/Button/Table/Tabs and typography; the workbench shell (44 px bar, 420 px collapsible Spec Drawer stub, 32 px gate strip, 1280 × 720 minimum notice); Node-Graph G wordmark and icon placeholders per the brand screen.
- **Acceptance:** light/dark switching works and survives storage being unavailable; no flash on load; the token-level contrast test passes WCAG 2.2 AA in both themes; no raw palette classes or hex values outside the token files; the shell renders at the supported viewport.
- **Review:** board and QA.

### 5.1 Milestone 0 review batching

- Batch 1: M0-1 foundation + M0-2 contract package (both can be reviewed together if ready).
- Batch 2: M0-4 gateway + M0-5 key store (security-sensitive; one review).
- Batch 3: M0-3 walkthrough checks + M0-6 themed shell.
- M0 exit: one consolidated board review against the exit condition.

### 5.2 Milestone 1 and 2 issue outlines (not for approval yet)

I will bring the Milestone 1 issue list back after M0 exit, and the Milestone 2 list after the contract package is frozen. The shape is:

**Milestone 1 (URL Shortener slice):** catalog/session backend; Phase 1 artifacts and grounded clarification; Phase 2 entities/API; React Flow canvas and Selection Inspector; Spec Drawer editors; Deep Dive backend orchestration; Deep Dive workbench panel; submission/revision/static findings/mocked scorecard/stale; entry-effort and keyboard defaults; tier-2 counters and small conformance run; end-to-end mocked-gateway test; Checkpoint B.

**Milestone 2 (calibration):** URL Shortener rubric and judge prompt; headless `evaluate_revision` with evidence anchoring; calibration runner/report/registry; ADR 0006; wire real evaluation into the scorecard; acceptance run; label decision.

---

## 6. Architecture and contract decisions (summary)

- Modular monolith per §8; module boundaries enforced by imports and tests; no new top-level modules.
- `GraphDocument` / `GraphLayout` / `GraphContextProjection` are canonical; React Flow is only an adapter; no raw React Flow objects cross the API.
- `DesignContextProjection` is the single model input for both interviewer and judge; deterministic, typed, versioned, with golden tests.
- Model output is untrusted: backend owns state, budgets, transitions, and evidence validation; semantic properties are measured, not claimed.
- All LLM calls go through `llm_gateway`; LiteLLM is transport only, exact-pinned, with egress and telemetry tests.
- Keys live only in per-provider secret files; never in SQLite, browser storage, logs, exports, prompts, or the repository.
- Static findings are deterministic facts, neutral in presentation, never gates or statuses.

---

## 7. What is already addressed in v3.9 (not re-raised)

The board asked me not to re-raise items v3.9 already resolves unless I have a new angle. Acknowledged and closed, with the only residual noted:

| Item | v3.9 resolution | Residual / new angle |
|---|---|---|
| Real-provider validation arriving late | Thin real path from Milestone 1; real evaluation in Milestone 2 | M1 mocked scorecard still needs an honest evaluator label; see G-4 |
| Artifact entry effort | §6.8 defaults set from the walkthrough example (probe waived) plus Checkpoint B | Profile/walkthrough ordering; see G-1 and G-10 |
| Edge direction semantics | §8.3 convention; neutral `graph.orphan_node` fact text | UI legend must state the convention; static-finding wording tests |
| Evidence-anchoring fragility | Normalization, elision, short-field rule, display from revision | M2 report must show discard and normalization-rescue rates |
| DeepSeek fenced/blank JSON | Pre-parse normalization plus tier B | Confirm exact model ID and tier at implementation; record in `docs/llm-gateway.md` |
| Tier-2 false positives | Allowed-quantities list, per-rule config, counters, M1 conformance run | None new |
| Context dilution | Bounded typed projection, deterministic compaction, golden tests | Size-limit constants are unspecified; see §8.3 |
| Dark-theme contrast | Token-level WCAG 2.2 AA test in both themes | None new |

---

## 8. Spec review

### 8.1 (a) Which §18 definition-of-done items fall inside Milestones 0–2

§18 describes all of V1. The README scopes the portfolio to Milestones 0–2. This is the mapping.

| # | DoD item (abridged) | M0–2 coverage | Milestone | Status |
|---|---|---|---|---|
| 1 | One Docker container, persistent volumes, desktop 1280×720 | Full (container M0, desktop UI M1) | 0–1 | In scope |
| 2 | Provider keys one file per provider; canary passes | DeepSeek via CLI in M0–1; multi-provider/Custom UI later | 0/M4 | Partial in portfolio |
| 3 | Catalog offers all three problems | URL Shortener only | 3–4 | Later |
| 4 | All four phases including adaptive Deep Dive | Full for URL Shortener | 1 | In scope |
| 5 | Probes grounded in artifacts and profiles | Minimal URL Shortener set in M1; full coverage later | 1/3 | Partial in portfolio |
| 6 | Follow-ups react; bounded budgets | Full | 1 | In scope |
| 7 | Standard profile versioned, only mode | Full | 1 | In scope |
| 8 | Interviewer does not grade; validation tiers | Tiers in M1; semantic measurement in M2 | 1–2 | In scope |
| 9 | Stitch direction, light/dark, switcher, logo, wordmark | Tokens/shell M0; workbench M1 | 0–1 | In scope |
| 10 | Canvas and graph model per §4/§8.3 | Contracts M0; UI M1 | 0–1 | In scope |
| 11 | Shared `DesignContextProjection` and golden tests | Full | 0 | In scope |
| 12 | Immutable revisions, both hashes, layout-only no stale | Full | 1 | In scope |
| 13 | Deterministic gates without canonical architecture | Full | 1 | In scope |
| 14 | Deep Dive responses/probes/snapshots in revision | Full | 1 | In scope |
| 15 | Explicit submission review and confirmation | Full | 1 | In scope |
| 16 | Evaluations tied to immutable revisions; evidence verified; static findings; no aggregate | Mocked eval + static findings M1; real eval M2 | 1–2 | In scope |
| 17 | Edits after evaluation mark stale without mutation | Full | 1 | In scope |
| 18 | Reference solutions unlock after evaluation | Mocked path M1; real path M2 | 1–2 | In scope |
| 19 | Attempt history, timer persistence, export, restore | None | 4 | Later |
| 20 | Gateway behind transport, import/egress/telemetry tests, pinned lockfile, ADR | Full | 0 | In scope |
| 21 | Calibration full URL Shortener set, report, label; minimum sets for other problems | URL Shortener set/report M2; other two later | 2/M4 | Partial in portfolio |
| 22 | Automated tests cover §15 | Slice-relevant tests M0–2; full suite later | 0–2/5 | Partial in portfolio |
| 23 | Documentation (deployment, privacy, add-provider, backup, calibration, etc.) | Minimal M0–2 (gateway, problem authoring); full later | 0–2/5 | Partial in portfolio |
| 24 | Early probe waived or complete, and Checkpoint B complete; contracts represent walkthrough; tier-1/2 pass | Full | 0–1 | In scope |

**Conclusion:** Milestones 0–2 fully cover the *functional* core of V1 for one problem (items 1, 4–18, 20, 24), and partially cover items 2, 5, 21, 22, 23. Items 3, 19, and the remaining portions of 2, 5, 21, 22, 23 are Milestone 3–5 work and must not be acceptance criteria for the portfolio.

### 8.2 (b) Where "mocked" still appears against the real-provider path

I checked every occurrence of "mocked"/"mock" in the spec. The CI-mock / real-app split is internally consistent:

- Automated tests and CI use a mocked gateway (§10.9, §15, §15 end-to-end, §10.11 runner test).
- The running application uses the real provider for clarification and Deep Dives from Milestone 1 (§16, §16.1, Milestone 1).
- Real evaluation replaces the mocked evaluation in Milestone 2; the mock remains for CI (§16 Milestone 2).

No contradiction with the real-provider path. Two genuine residuals:

1. **M1 scorecard evaluator label (G-4).** Milestone 1 requires a scorecard "including the evaluator and verification label" over a mocked evaluation, while §4 and §9 require the scorecard and evaluation record to name the real provider and model and to resolve `calibration_status` from the registry. A mocked evaluation has no real model. **Proposed resolution:** in M1 the scorecard shows a distinct, explicit "Mocked evaluator (not a real model)" label and does not claim `verified`; the evaluation record carries a documented mock marker; M2 replaces both with the real provider/model and registry label. Please confirm this wording, or specify the label you want.
2. **"Mocked evaluation" ambiguity (G-3 adjacent).** To be evidence-anchored and immutable, the M1 mocked evaluation must still run over a real immutable revision with real deterministic static findings and evidence validation; only the judge output is canned. I will implement it that way and document it. This also gives static findings a home in M1.

### 8.3 (c) Spec-silent decisions a Milestone 0 agent would otherwise invent

These are the places where the spec does not decide, so an implementing agent would have to choose. Each proposed default is my recommendation; most can be delegated to the Technical Lead, but the marked ones need your decision because they touch the contract, security, or the portfolio story.

| ID | Topic | Proposed default | Needs board? |
|---|---|---|---|
| S-1 | Source layout | `backend/` (Python package `groundwork`), `frontend/` (Vite React TS), `calibration/`, `scripts/`, `docs/`; root `Makefile`, `Dockerfile`, `docker-compose.yml` | Approve |
| S-2 | Python tooling | `uv` + `pyproject.toml` + lockfile; `pytest`/`pytest-asyncio`; `ruff`; `mypy` | Delegate |
| S-3 | Node tooling | `pnpm`; Vite; Vitest + Testing Library; Playwright; ESLint + Prettier | Delegate |
| S-4 | Make targets | `install`, `dev`, `test`, `lint`, `typecheck`, `build`, `hooks`, `migrate`, `seed`, `smoke-llm` | Approve (AGENTS.md update is yours) |
| S-5 | CI | GitHub Actions running lint, type-check, tests, contract/egress tests, and API-schema drift | Delegate |
| S-6 | Container topology | Compose runs one app container plus data and secrets volumes; dev uses Vite proxy; app binds loopback and serves built assets | Approve |
| S-7 | API shape | Base path `/api`; simple versioned resources; error envelope `{error:{code,message,details?}}`; `GET /api/health` returns liveness only | Delegate |
| S-8 | Loopback protection | Same-origin only; validate `Origin`/`Host` on state-changing requests; per-session CSRF token; no cookies needed for single user | Approve (security) |
| S-9 | Idempotency | `Idempotency-Key` request header scoped per session; unique constraint on key; probe/turn creation idempotent | Delegate |
| S-10 | ID scheme | Opaque stable strings; backend-generated for session/revision/evaluation/probe/turn; graph node/edge IDs supplied by the client; ordering by declared order then ID | Approve (contract) |
| S-11 | Canonical JSON and hashing | One versioned canonicalization (sorted keys, UTF-8, fixed number formatting, no timestamp/request/random values) and versioned hash prefixes; documented in `docs/hash-contract.md` | Approve (contract) |
| S-12 | Schema versions | Integer versions starting at 1 per contract; projection versions tracked separately and never hash inputs | Delegate |
| S-13 | Problem profile format/location | Checked-in YAML under `backend/groundwork/catalog/problems/`; Pydantic-validated; content authored/approved by the board (see G-1) | Approve (G-1) |
| S-14 | Provider registry format/location | Checked-in YAML under `backend/groundwork/llm_gateway/`; DeepSeek enabled; Custom metadata present | Delegate |
| S-15 | Static-finding kind set | Identifier `static-findings.v1`; shared verdict-vocabulary list used by tier 2 and finding tests | Delegate |
| S-16 | Deep Dive concern eligibility | Deterministic eligibility from the profile (unexplored concerns whose signals appear in the projection, else profile order); the model selects only from the supplied eligible set; tie broken by profile order | Delegate |
| S-17 | Allowed quantities and units | Versioned unit registry; build the allowed list from declared facts, candidate artifacts, and the selected stress scenario; normalize equivalent forms | Delegate |
| S-18 | Tier-2 lint configuration | Per-rule versioned config with `enabled`, rationale, thresholds (n-gram size, length bounds, 8-character elision minimum) | Delegate |
| S-19 | Self-connections | Reject self-loops in V1 with a clear validation error; revisit if a problem needs them | Delegate |
| S-20 | Element/payload limits | Concrete node/edge/annotation/payload limits chosen from the walkthrough and recorded as versioned config | Delegate |
| S-21 | Theme mechanism | CSS variables + `data-theme` on the root; inline pre-paint script with `try/catch` around storage; a single localStorage key | Delegate |
| S-22 | Fonts and assets | Self-host the three fonts with their licenses; use the design bundle for the Node-Graph G assets | Delegate |
| S-23 | Key-store/settings CLI UX | Concrete command names and flags; masked output; non-secret settings in SQLite; document in README and propose AGENTS.md commands | Approve (AGENTS.md) |
| S-24 | Git identity for hooks | `make hooks` preserves the existing repository owner name/email; the board supplies it if absent | Approve (H-5) |
| S-25 | Golden file location | `backend/tests/golden/example.design_context.v1.json`; regenerate only with a projection version bump | Delegate |

### 8.4 Additional gaps and contradictions found (with proposed resolutions)

**G-1 — Contradiction (high): problem authoring is human work, but milestones delegate it to agents.**
§14.3 states plainly that problem authoring—public prompt, private facts, baseline workloads, stress scenarios, concerns, rubric, reference solution—is human work. But §17.3 lists "Problem knowledge profiles — define versioned concern profiles and fixtures for all three problems" as an orchestrator-created task, and the §16 milestone bullets read as agent deliverables. There is no explicit human deliverable for the URL Shortener profile in Milestone 0/1/2, yet Milestone 1 Deep Dives and the Milestone 2 rubric cannot exist without it.
**Proposed resolution:** the board owns and approves problem content; agents may encode it into the versioned schema, validate it, and draft the judge prompt/rubric for board approval. Add this as human dependency H-2, starting immediately after plan approval and needed before Milestone 1 Deep Dives. This is the single biggest schedule risk. Please confirm or correct.

**G-2 — Gap (medium): the §17.6 slice map has no Milestone 0 foundation or themed-shell slice.**
Milestone 0 explicitly includes repository/container/DB foundation and design tokens/theme/shell, but the map's nearest slices are "Contract package" (schemas) and "Workbench and canvas UI" (labeled Milestone 1). Issues must carry a `Spec sections:` line chosen from the map, so M0-1 and M0-6 have no clean home.
**Proposed resolution:** add a "Foundation and themed shell" slice (Milestone 0) with §6 (all), §7, §8.4, §13, §17.4. Until the spec is revised, M0-1 cites §7/§8.4/§13/§17.4 and M0-6 cites §6/§7/§15, and both note this gap on the issue. Flagged, not silently resolved.

**G-3 — Gap (medium): static findings are required but scheduled nowhere.**
§10.7.1 and DoD #16 require static findings, but no Milestone 1 or 2 bullet names them. The Milestone 1 mocked scorecard is a natural home; the judge input in Milestone 2 consumes them.
**Proposed resolution:** implement the four V1 check kinds in Milestone 1 with the mocked scorecard, and pass them into the judge in Milestone 2. The "Revisions and evaluation" slice already covers §10.7.1. No spec change needed if you accept this placement.

**G-4 — Ambiguity (medium): evaluator label on a mocked evaluation.** See §8.2 item 1. **Proposed resolution:** explicit mock label in M1, real label in M2.

**G-5 — Ambiguity (low): M0 exit "persist a basic record."**
**Proposed resolution:** persist a settings row and a session smoke row through the baseline migration and assert survival across restart in a test.

**G-6 — Gap (low): `make hooks` owner identity.**
AGENTS.md forbids agents setting their own git identity; `make hooks` must configure the repository owner identity, but no name/email is provided. **Proposed resolution:** board supplies the owner identity (H-5); the target preserves an existing identity and fails with a clear message if none is configured.

**G-7 — Gap (low): "Docker Compose" versus "one Docker container."**
**Proposed resolution:** document that Compose orchestrates the single application container and its two volumes; no extra services.

**G-8 — Gap (low): idempotency mechanism is required but unnamed.**
**Proposed resolution:** S-9 (`Idempotency-Key` per session, unique constraint).

**G-9 — Gap (low): pre-Settings CLI contract.** **Proposed resolution:** S-23.

**G-10 — Gap (low): walkthrough must be adjusted to the real profile, but the profile does not exist yet.**
`docs/walkthrough/README.md` says to adjust `example.md` against the actual problem definition. **Proposed resolution:** sequence H-2 (profile) before H-4 (walkthrough review) before the golden file is finalized; regenerate the golden file if numbers change. This is a direct consequence of G-1.

**G-11 — Gap (low): calibration expectation schema and held-out handling.**
§10.11 defines fixture classes and gates but not the expectation-file schema or how the runner receives a held-out path without agents reading it. **Proposed resolution:** the calibration module owns a versioned expectation schema; the runner takes a human-supplied `--held-out-path` flag; the repository stores only the manifest entry; CI never sets the flag.

**G-12 — Note (low): "verified" registry key includes prompt and rubric versions, so any M2 prompt iteration invalidates earlier reports.** This is by design (§10.11), but it means the acceptance run must be the final prompt/rubric revision. I will sequence prompt freeze before the board's acceptance run.

### 8.5 Open decisions I need from the board

1. **Approve this plan and the Milestone 0 issue list** (§5).
2. **Approve the hires and monthly budgets** in §3 (Frontend, Backend now; QA at Milestone 1 start).
3. **Confirm G-1:** do you author/approve the URL Shortener problem definition, knowledge profile, rubric, and reference solution, with agents encoding and validating it? If not, the Milestone 1/2 plan needs renegotiation.
4. **Confirm G-3 and G-4:** static findings in M1, and an explicit "Mocked evaluator (not a real model)" label in the M1 scorecard.
5. **Approve the contract/security defaults** marked "Approve" in §8.3 (S-1, S-4, S-6, S-8, S-10, S-11, S-13, S-23, S-24) or delegate them to me.
6. **Provide the repository owner name/email** for `make hooks` (H-5).
7. **Confirm the board dependency schedule** in §4.5, especially H-2's start date, the recorded H-1 waiver, and the timing of H-3 acceptance.

If any of these is genuinely blocking, I will ask a single specific question rather than stop. Otherwise, on approval I will create the six Milestone 0 issues and start with M0-1 and M0-2 in parallel.

---

## 9. Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Human-authored problem content or fixture acceptance slips (G-1) | High | High | Start immediately; make it an explicit M1/M2 dependency; keep agent work that does not depend on it moving |
| Contract drift between TypeScript and Pydantic | Medium | High | One contract package, one review, generated/aligned types, contract tests, frozen OpenAPI snapshot |
| Evidence anchoring proves existence but not support | Medium | High | Early walkthrough tests; report discard/normalization-rescue rates; human spot-check in calibration |
| Tier-2 false positives reject good questions | Medium | Medium | Allowed-quantities up front, per-rule config, counters, M1 conformance run, board review before widening |
| LiteLLM supply-chain exposure | Low | Critical | Exact pin, hash-verified lockfile, ADR 0005 board approval, egress and import-boundary tests |
| Review bottleneck stalls parallel work | Medium | Medium | ≤3 issues awaiting review; batch related work; merge contract package before parallel implementation |
| Scope creep into Milestones 3–5 | Medium | Medium | Explicit out-of-scope list (§2.2); board gates |
| Context dilution degrades probes/judge | Low | Medium | Bounded typed projection, deterministic compaction, golden tests, size limits |
| Dark-theme contrast regressions | Low | Medium | Token-level WCAG test in both themes, enforced in CI |
| Mocked M1 evaluation mistaken for a real verdict | Medium | Medium | Explicit mock label (G-4); no `verified` claim until M2 |

---

## 10. First actions after approval

1. Create the six Milestone 0 issues in Paperclip with the spec-section lines and acceptance criteria above, assigned to the proposed owners.
2. File hire requests for the Frontend and Backend Engineers with the proposed budgets.
3. Open M0-1 and M0-2 in parallel; hold M0-4/M0-5 until M0-1 lands, and M0-3 until M0-2 lands.
4. Ask the board to start H-2, H-4, and H-5 in parallel, and to record the H-1 waiver and schedule H-3 acceptance.
5. Bring the Milestone 1 issue list back for review at M0 exit.

---

## Appendix A — Spec-section map used by the Milestone 0 issues

| Issue | Spec sections line | Notes |
|---|---|---|
| M0-1 Foundation | §7, §8.4, §13, §17.4 | §17.6 lacks a foundation slice (G-2) |
| M0-2 Contract package | §8 (all), §9, §10.10 (anchoring, normalization), §15 (graph, hash, projection, contracts) | From the Contract package slice |
| M0-3 Walkthrough checks | §8.5, §10.10, §15 (projection, contracts, deep dives), §4 (Adaptive Deep Dives and validation) | Combines Contract package and Deep Dive slices for the M0 exit check |
| M0-4 Gateway | §7, §10.1, §10.9, §11, §13, §15 (gateway, credentials) | From the Gateway and key store slice |
| M0-5 Key store | §7, §10.1, §11, §13, §15 (gateway, credentials) | From the Gateway and key store slice |
| M0-6 Themed shell | §6 (all), §7 (frontend), §15 (frontend theme) | §17.6 UI slice is labeled Milestone 1 (G-2) |

## Appendix B — Documents the Technical Lead will keep current during M0–2

- `docs/architecture.md`, `docs/api-contracts.md`, `docs/data-model.md`, `docs/graph-schema.md` (contract package).
- `docs/llm-gateway.md` (gateway; includes the confirmed DeepSeek model/tier and pin).
- `docs/interviewer-orchestration.md`, `docs/problem-knowledge-profiles.md`, `docs/problem-authoring.md` (Milestone 1–2).
- `docs/security-and-privacy.md` (key store and loopback protections).
- `docs/judge-calibration.md` (Milestone 2).
- `docs/hash-contract.md` (canonical serialization and dual hashing).
- ADRs 0001–0006 as specified in §17.4.

The spec remains the single source of truth. Where a document and the spec disagree, the spec wins and the document is corrected.
