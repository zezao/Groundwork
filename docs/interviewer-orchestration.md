# Interviewer orchestration

Status: Phase 1 clarification and the minimal adaptive Deep Dive implemented.
Canonical rules: `docs/spec/spec.md` §8.1, §5.6, §10.2–§10.5.

Deep Dives are a bounded, application-controlled state machine, not an
autonomous agent runtime. The backend decides whether a request is allowed and
applies the transition; the model cannot mutate records, the graph, or state.
The interviewer never grades (spec §10.6).

## Phase 1 clarification

The `interview` module owns the clarification operation. The service:

- loads the session's pinned problem profile and checks that the bundled
  version still matches;
- enforces the profile's question budget before calling the provider;
- builds a prompt from the public prompt, the answerable facts with stable IDs,
  the clarification policy, and the candidate's question — never the draft
  architecture, concerns, rubric, stress scenarios, or reference solution;
- treats the candidate's question as untrusted data;
- resolves every supporting fact ID against the answerable set and runs the
  shared tier-1/tier-2 rules plus the technology/pattern rule;
- replaces an unsupported or invalid answer with the standard "not specified"
  fallback rather than weakening it, and records rejection counts by rule ID;
- persists the exchange with a per-session sequence and idempotent retries, and
  keeps the provider call outside the database transaction.

`InterviewService.load_exchanges` exposes the persisted history in the frozen
`ClarificationExchange` shape for a submitted snapshot. The real provider is
used by the running application; tests and CI inject a canned transport.

## Deep Dives

The `deep_dives` module owns the bounded workflow. The Standard interviewer
profile is versioned application configuration in
`catalog/interviewer.py` with three primary probes and two follow-ups per probe.

- **Context.** `context.py` builds the shared `DesignContextProjection` from the
  canonical graph and artifacts, attaches the pinned profile's facts, concerns,
  stress scenarios, allowed quantities, and the remaining budget. It never reads
  raw artifact rows or React Flow objects.
- **Eligibility.** A concern is eligible when the pinned profile defines it and
  no probe (active, completed, or skipped) has used it. The model selects one
  eligible concern; the backend rejects any other.
- **Generation and follow-up.** The model calls go only through
  `llm_gateway.generate_deep_dive_probe` and `continue_deep_dive`. Model output
  is validated before anything is persisted: concern/scenario eligibility,
  artifact references, absent-role claims, one-question shape, verdict words,
  unsourced quantities, and expected-consideration overlap. A failure shares one
  constrained repair attempt, then becomes a recoverable error counted by rule
  ID.
- **Persistence and recovery.** A probe stores a compact projection snapshot and
  fingerprint plus every version that produced it. A candidate turn is committed
  before the next provider operation; a pending idempotency record lets a retry
  resume instead of duplicating the message. Provider failure never discards a
  saved answer.
- **State machine.** The session is `not_started`, `active`, `completed`, or
  `finished_early`; a probe is `active`, `completed`, or `skipped`. Closing the
  last eligible probe or exhausting the primary budget completes the session;
  finishing early records `finished_early`. The model may request `ask_followup`
  or `close_probe`, but only application code applies the transition and the
  follow-up cap.
- **Idempotency.** Every state-changing endpoint accepts `Idempotency-Key` and
  replays the original response; a browser retry cannot create a duplicate probe
  or candidate message.

`DeepDiveService.load_history` exposes the persisted probes and turns in the
frozen contract shapes for a submitted snapshot, so the future submission and
judge slices read the same records the interviewer produced.

## Model and call shape

The interviewer uses the active provider/model from settings. Since the
`deepseek-flash` migration it is the default model; `deepseek-chat` stays
selectable as a legacy entry. Every interviewer operation sends temperature 0
and resolves its reasoning effort and completion budget through the gateway's
`resolve_generation_settings` (`docs/llm-gateway.md`), the same model-level
policy the judge uses. With the default `deepseek-flash`, clarification and
Deep Dive calls therefore send `reasoning_effort=high` and a 65,536-token budget;
`deepseek-chat` sends no effort and a 4,096-token budget.

Earlier conformance reports under the previous per-operation budgets and
no-effort call shape remain in `calibration/reports/` as historical evidence;
they are not the current call shape. The runner records the effective reasoning
effort, output budget, and a call-shape note in new reports.
`--reasoning-effort` remains a calibration-only flag: it can enable thinking
for a model whose registry entry sends no effort, but with `deepseek-flash` it
does not change the request, because the registry already records `high` and
LiteLLM's DeepSeek mapping only toggles thinking on for any non-`none` value.
A meaningful call-shape comparison therefore needs a model with different
registry settings.
