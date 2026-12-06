# 0004 — Bounded Deep Dive orchestration

- Status: Accepted (board approved the Milestone 0 contract package on
  2026-12-06 per spec §17.5)
- Date: 2026-12-05

## Context

Deep Dives are application-controlled: the backend decides which concerns are
eligible, enforces probe and follow-up budgets, validates every artifact
reference, persists candidate turns before the next provider call, and applies
state transitions. The model returns one structured probe or follow-up; it
cannot call tools, mutate the graph, submit an evaluation, or change
application state (spec §4, §8.1, §10.9).

The narrow contracts for probes and turns must be frozen before parallel
frontend/backend work, but the full orchestration service lands in Milestone 1.

## Decision

Use an explicit, versioned application state machine and service, not an
autonomous agent runtime. No LangGraph, multi-agent framework, message broker,
or separate worker is introduced for V1 Deep Dives.

Probe and turn shapes are frozen as typed Pydantic models:

- Model output (`ProbeGenerationResult`, `FollowUpResult`) is untrusted and
  strictly validated, including concern eligibility, artifact references,
  `stress_scenario_id`, and `asserted_absent_roles`.
- A persisted `DeepDiveProbe` records its context snapshot, context fingerprint,
  profile/prompt/provider/model/capability/graph versions, status, and
  follow-up count. The "hypothetical" label is derived from the persisted
  `stress_scenario_id`, never from question wording.
- A persisted `DeepDiveTurn` retains role (`interviewer`/`candidate`), stable
  per-probe sequence, operation type, and optional validated references.
  Candidate turns are saved before the next LLM operation, and interviewer
  turns are never candidate evidence.

The shared model context is the `DesignContextProjection`; the graph portion is
the `GraphContextProjection`. Neither includes layout, icons, viewport,
selection, rubric content, or interviewer rationale.

## Consequences

- Orchestration logic is testable without a provider and without a framework.
- Budgets and transitions hold regardless of model output.
- Idempotency keys and stable per-probe sequencing protect against browser
  retries and provider failures without duplicate messages.
- Adding a framework later requires an ADR and demonstrated complexity, not
  anticipation.
