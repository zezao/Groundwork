# Data model

Status: skeleton. Canonical rules: `docs/spec/spec.md` §8.4 and §9.

SQLite is used with WAL journalling, enforced foreign keys, short write
transactions, and Alembic migrations. The database and the per-provider secret
directory are persisted on host-mounted container volumes.

Milestone 0 baseline contains:

- `app_settings` — non-secret key/value settings.
- `smoke_records` — a seed record proving data survives a restart.

Milestone 1 adds the mutable interview session and an idempotency record
(migration `0002_sessions_artifacts`), plus the canonical graph columns
(migration `0003_session_graph`):

- `interview_sessions` — the mutable working session. It pins the problem,
  knowledge-profile, rubric, and interviewer-profile IDs/versions at creation
  (spec §14.2), stores the current Phase 1–2 artifacts as canonical JSON of the
  frozen `SnapshotArtifacts` contract, and carries `current_phase`, a
  monotonically increasing `revision` used for optimistic concurrency, and
  creation/update timestamps. `graph_document_json` and `graph_layout_json`
  store the canonical `GraphDocument` and the presentation-only `GraphLayout`
  separately, so a layout-only save never changes the semantic graph. Their
  JSON is canonical and contains no React Flow objects.
- `idempotency_records` — one row per caller-supplied `Idempotency-Key`, keyed
  by the key and scoped to an operation. It stores the request hash and the exact
  serialized response so a retried create/save/phase change returns the original
  result instead of duplicating a session or advancing the revision twice. A
  key reused for a different request is rejected.

The Phase 1 clarification slice adds (migration `0004_clarifications`):

- `clarification_records` — one candidate question and its grounded answer,
  keyed by `(session_id, sequence)` with a unique constraint so a retry cannot
  duplicate an order. It stores the supporting fact IDs, grounding flag,
  fallback rule IDs, provider/model/capability tier, prompt-template version,
  and normalization/repair flags. It stores no prompt, key, or raw provider
  payload. `InterviewService.load_exchanges` converts these rows into the frozen
  `ClarificationExchange` shape a submitted `RevisionSnapshot` carries.
- `validation_rule_counts` — counts of tier-1/tier-2 rule violations keyed by
  stable rule ID. Only counts are stored; candidate text, prompts, and model
  output are never recorded (spec §10.10).

The Deep Dive slice adds (migration `0005_deep_dives`):

- `interview_sessions.deep_dive_status` — the session-level outcome
  (`not_started`, `active`, `completed`, or `finished_early`). Provider-operation
  `pending`/`failed` state is transient and is never written here (spec §5.6).
- `deep_dive_probes` — one validated primary probe, keyed by
  `(session_id, probe_order)` so a retry cannot duplicate an order. It stores the
  selected concern, candidate-facing title/question, internal selection
  rationale, validated artifact references, the optional `stress_scenario_id`,
  the frozen `ProbeContextSnapshot` with its fingerprint, and the
  profile/prompt/provider/model/capability/graph/projection versions used. The
  context snapshot keeps a historical question understandable after the candidate
  edits the graph. No prompt, key, or raw provider payload is stored.
- `deep_dive_turns` — interviewer and candidate turns, keyed by
  `(probe_id, sequence)`. Each row stores the role, content, operation type,
  validated artifact references, and (for interviewer turns) provider/model/turn
  prompt version. Candidate turns carry no provider metadata. A candidate turn is
  committed before the next provider call; a pending idempotency record lets a
  retry resume generation without duplicating the message.

`DeepDiveService.load_history` converts these rows into the frozen
`DeepDiveProbe`/`DeepDiveTurn` shapes a submitted `RevisionSnapshot` carries.
The module-level `load_persisted_probes`/`load_persisted_turns` helpers expose
the same rows to the submission slice. `InterviewService.load_exchanges` and
`load_clarification_exchanges` expose the clarification history it snapshots.

The submission and evaluation slice adds (migration
`0006_revisions_evaluations`):

- `interview_revisions` — one immutable submitted revision, keyed by
  `(session_id, revision_number)` so a retry cannot duplicate a number. It stores
  the canonical `RevisionSnapshot` JSON, both SHA-256 hashes, the five hash-input
  version references, the graph/design projection schema versions, the excerpt
  normalization version, and the canonical `DesignContextProjection` fingerprint.
  Rows are inserted once and never updated, so later edits cannot rewrite a
  prior snapshot.
- `evaluations` — one evaluation bound to exactly one revision. It records the
  evaluator provider/model/capability tier and `calibration_status`, the
  `evaluator_kind`/`evaluator_label`/`is_mock` marker, the evaluated
  `semantic_content_hash`, the rubric/judge-prompt/evaluation-schema/graph/
  projection/normalization/check-kind-set versions, the projection fingerprint,
  a `status` (`pending`/`running`/`completed`/`failed`/`interrupted`), the
  structured result (criteria plus backend-merged static findings), sanitized
  error information, and created/completed timestamps. A revision may have more
  than one evaluation if a retry or re-evaluation is requested; completed rows
  are never overwritten. Startup recovery marks a stale `running`/`pending` row
  `interrupted`.

Catalog problem profiles are checked-in versioned application data, not
database rows. `backend/src/groundwork/catalog/data/url_shortener.json` and
`backend/src/groundwork/catalog/data/real_time_chat.json` are parsed and
validated once per process; the private facts, stress scenarios,
concerns, rubric, and reference solution never leave the backend through the
catalog API. The current profile schema version is 2. A reference solution
carries restated requirements plus an ordered list of problem-authored
`{key, title, content}` sections, alternatives, and strong Deep Dive coverage;
the version 1 URL-Shortener-specific fields are rejected. Profiles are not
stored in SQLite, so this schema change requires no data migration.

## LLM settings keys

The `settings` module stores only non-secret values in `app_settings`. The
current keys are:

| Key | Value |
|---|---|
| `llm.active_provider_id` | Active registry provider ID. |
| `llm.active_model` | Active model ID for that provider. |
| `llm.evaluation_provider_id` | Optional provider ID for the judge override. |
| `llm.evaluation_model` | Optional judge model override. |
| `llm.base_url.<provider_id>` | Optional user-configured base URL. |

Provider API keys are never stored here. Whether a provider is configured is
derived from the per-provider credential file under
`<secrets_dir>/providers/<provider_id>.json` (spec §11). A provider base URL is
only accepted when the registry marks that provider as allowing a custom base
URL, and it must be an absolute `http` or `https` URL with a host.
