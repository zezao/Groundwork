# Architecture

The canonical architecture rules live in `docs/spec/spec.md` §7, §8, and §8.1.
ADRs are in `docs/adr/`. This document summarizes how the modules fit together
and walks the two flows that matter most: the product's interview/evaluation
flow and the separate judge-calibration loop.

Groundwork is a modular monolith: React frontend, FastAPI backend, SQLite, one
Docker container. Module boundaries and their ownership are described in spec
§8. Cross-module calls go through a module's public interface.

## Module map

| Module | Responsibility | Key docs |
| --- | --- | --- |
| `catalog` | Versioned problem profiles, rubrics, interviewer profiles | `docs/problem-authoring.md`, `docs/problem-knowledge-profiles.md` |
| `sessions` | Session state, drafts, phase gates, revisions | `docs/api-contracts.md`, `docs/hash-contract.md` |
| `artifacts`, `graph` | Structured artifacts and the canonical `GraphDocument` / projection contracts | `docs/graph-schema.md`, `docs/contracts.md` |
| `deep_dives` | Bounded adaptive interviewer orchestration | `docs/interviewer-orchestration.md` |
| `evaluation` | Submission review, immutable revisions, static findings, the judge, scorecards | `docs/api-contracts.md`, spec §10.7–§10.10 |
| `llm_gateway` | The only module that calls providers; structured output, repair, egress rules | `docs/llm-gateway.md` |
| `calibration` | Offline fixture runner, reports, verified-model registry | `docs/judge-calibration.md` |
| `settings`, `secrets` | Active provider/model selection and per-provider key files | `docs/security-and-privacy.md` |

## Product flow: interview to scorecard

The product never compares a candidate with calibration fixtures or with the
reference solution. The judge evaluates the candidate's own artifacts against
the problem's rubric. Calibration fixtures exist only to measure the judge
(see the next section).

```text
Phases 1–3 — interview (mutable draft)
  Candidate edits requirements/entities/API/graph and answers Deep Dives
        │
        ▼
  Deterministic input validation and phase gates
  (catalog/sessions/contracts; never an LLM; completeness, not quality)
    • Phase 1: >=2 FRs and >=1 NFR with a numeric target
    • Phase 2: >=1 entity and >=1 valid API operation
    • Phase 3: >=2 structurally valid nodes and >=1 valid edge
        │
        ├── gate fails ──► blocked message describes how to satisfy it
        │                  (drafts autosave; nothing is discarded)
        │
        └── gate passes
              │
              ▼
  LLM-backed interviewer (clarification or Deep Dive), through llm_gateway
    • Backend builds the bounded context from the shared projection
    • Model output is untrusted; validated before it is shown or persisted
        Tier 1 structural (deterministic): schema, IDs exist, budgets,
               candidate-only citations         → one repair, then error
        Tier 2 lint (heuristic, versioned): no verdict vocabulary, one
               question, allowed quantities, no overlap with profile/
               rubric/reference text          → shares repair, then fails
        Tier 3 semantic: not checked per call in V1; measured by the
               interviewer conformance suite (spec §10.10, §10.11)
    • Accepted question persists; the candidate answers; artifacts evolve
        │
        ▼
  Submission Review (GET .../submission; read-only)
    • Summarizes included artifacts and coverage
    • Candidate explicitly confirms (POST .../revisions)
        │
        ▼
  Immutable revision created (snapshot + content/semantic hashes) and a
  durable evaluation record; reference solution unlocks only on completion
        │
        ▼
  Deterministic backend work before the judge (no LLM):
    • compute_static_findings(snapshot)   → the four §10.7.1 kinds
    • build_projection(snapshot)          → DesignContextProjection
    • build_judge_input(...)              → frozen JudgeInput
        │
        ▼
  Judge call through llm_gateway (evaluate_revision, temperature 0.0)
    • Input: public problem, rubric (pass/partial/fail definitions),
      candidate projection, citable evidence inventory, static findings
      (never calibration fixtures or the reference solution)
    • Candidate text is delimited and treated as untrusted data
    • One structured call for the whole rubric (ADR 0006; per-dimension
      exists only as a calibration comparison)
    • Output per criterion: status, rationale, evidence, strengths, gaps,
      improvements. No aggregate score.
        │
        ▼
  Deterministic tier-1 validation specific to the revision
    • Output schema; exactly one result per rubric criterion
      → one constrained domain repair, then fail closed
    • Every evidence reference and excerpt must anchor in the cited
      candidate-authored field through the versioned normalization
      → unanchored items are removed and counted; never rendered
        │
        ▼
  Evaluation persisted: provider, model, capability tier, judge-prompt/
  rubric/schema versions, evidence stats, static findings, and
  calibration_status resolved by exact registry lookup
        │
        ▼
  Scorecard for that immutable revision
    • Criteria grouped by dimension, separate PASS/PARTIAL counts,
      rationale, anchored evidence (display text comes from the revision),
      strengths, gaps, improvements
    • Static findings section (facts, never statuses)
    • Evaluator provider/model and verified/unverified label
    • No numerical aggregate score
        │
        ▼
  Later semantic edits mark the evaluation stale but never rewrite it;
  layout-only edits do not stale it; a new submission creates the next
  revision; re-evaluating the same revision creates a new evaluation.
```

Sources: `sessions`, `artifacts`, `graph`, `deep_dives`, `evaluation`,
`llm_gateway`, `contracts`; rules in spec §4, §5, §9, §10.6–§10.10.

## Calibration flow: measuring the judge

Calibration is offline from the product's user flow: it runs the real headless
judge over fixture submissions with expectation files, and the resulting report
is the only basis for a `verified` label. It is documented in full in
`docs/judge-calibration.md`; rules are in spec §10.11.

```text
Fixture set (calibration/fixtures/<problem_id>/)
  • one candidate submission + expectations per class: strong, mediocre,
    broken, unconventional_valid, adversarial
  • at least one fixture holds a completed Deep Dive and one skips them
  • authorable fixtures are checked in; the held-out fixture (by default the
    adversarial one) lives outside the repository and every agent workspace
        │
        ▼
`calibration judge` runner (backend `calibration` module)
  • real provider through llm_gateway, exact product configuration
  • N=5 calls per fixture by default
  • --held-out-dir supplies the board-held-out fixture at acceptance
  • --evidence-support supplies aggregate human spot-check counts
        │
        ▼
Gates and metrics (spec §10.11): ordering, agreement, stability, evidence
integrity, evidence support (reported, not blocking), injection resistance
        │
        ▼
Versioned report persisted under calibration/reports/ (JSON + Markdown)
  • model, capability tier, call shape, versions, call counts, per-fixture
    metrics, gate results, verification basis; no prompts, candidate text,
    provider payloads, or credentials
        │
        ▼
Registry: backend/src/groundwork/calibration/data/verified_models.json
  • exact (provider, model, judge-prompt version, rubric id, rubric version)
  • a verified entry requires board-reviewed fixtures, an independent
    held-out fixture, and a report link; the validator enforces this
  • evaluation resolves calibration_status from this registry at runtime
```

CI runs the same runner against a canned transport to validate schemas; it
makes no real provider calls. The board-owned acceptance run is manual and is
never delegated.
