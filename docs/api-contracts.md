# API contracts

Canonical rules: `docs/spec/spec.md` §8.2, §8.3, §8.5, §9, §10.7–§10.10.
Frozen implementation: `backend/src/groundwork/contracts/`. Aligned frontend
types: `frontend/src/contracts/index.ts`. Hashing rules:
`docs/hash-contract.md`. Graph rules: `docs/graph-schema.md`.

Status: **narrow V1 contracts frozen for Milestone 0**. The OpenAPI snapshot
and CI drift check attach to the application once the API surface exists; the
contract shapes below are the reviewed baseline that surface must use.

## Contract package

| Area | Model(s) | Version |
|---|---|---|
| Artifacts | `FunctionalRequirement`, `NonFunctionalRequirement`, `Assumption`, `Estimate`, `Entity`, `ApiOperation`, `DataFlow` | `ARTIFACT_SCHEMA_VERSION = 1` |
| Graph | `GraphDocument`, `GraphLayout` | `1` |
| Graph projection | `GraphContextProjection` | `1` |
| Design projection | `DesignContextProjection` | `1` |
| Revision | `RevisionSnapshot`, `RevisionRecord` | `1` |
| Judge | `JudgeInput`, `JudgeOutput`, `StaticFinding`, `CriterionResult`, `Evidence` | `1` / `1` |
| Deep Dives | `DeepDiveProbe`, `DeepDiveTurn`, `ProbeGenerationResult`, `FollowUpResult` | `1` |
| Clarification | `ClarificationAnswerResult` (model output), `ClarificationExchange` (projection/snapshot) | — |
| Normalization | excerpt normalization and elision matching | `1` |

All contract models set `extra="forbid"` and are immutable. Unknown fields are
rejected, so nothing can reach a prompt without being in a schema (§8.5 rule 2).

## Artifacts

- Functional requirements carry `id`, `priority`, and `text`.
- NFRs carry `id` and the candidate's `text`, plus optional structured
  `metric`, `threshold`, `unit`, and `scope`. Static checks never parse prose to
  recover a target: a numeric target is present when `threshold` is set
  (non-null and non-empty) or when `text` contains a digit (§10.7.1).
- Assumptions and estimates are minimal. Estimates may carry optional
  `calculation` and `implication`.
- Entities carry `name`, optional `purpose`, typed `fields` (with independent
  `nullable` and `constraints`), `keys`, `relationships`, and optional
  `lifecycle_notes`.
- API operations carry an interface type, method and path/operation name,
  optional `purpose`, **optional** `supports_requirement_ids` (`null` means
  "not recorded"; the `requirements.unlinked_api` finding reads this field
  only), request/response shapes, auth, idempotency, error semantics, and
  consistency notes.
- The optional data flow is an ordered list of typed steps.

## Projections

`GraphContextProjection` and `DesignContextProjection` are the only shapes the
interviewer and judge read candidate content through.

- `DesignContextProjection` embeds `GraphContextProjection` and carries
  functional requirements, NFRs, assumptions, estimates, entities, API
  operations, optional data flow, clarification pairs, and Deep Dive turns.
- Clarification answers are `interviewer`-authored; questions are `candidate`-
  authored. Deep Dive turns preserve `candidate` / `interviewer` role.
- Candidate content only: rubric content, evaluator notes, reference-solution
  content, interviewer `rationale`, layout positions, `icon_key`, viewport,
  selection, hover, and focus never appear.
- Ordering is normalized by ID, so the same content in a different insertion
  order serializes byte-identically. Candidate order inside an annotation or
  field list is preserved.
- Nothing in a projection carries a timestamp, request ID, or environment
  value.

The checked-in golden file
`backend/tests/golden/example.design_context.v1.json` locks the projection of
`docs/walkthrough/example.md`. A change to the projection output fails the test
until the projection version and golden file are updated together.

## Revisions

`RevisionSnapshot` is the immutable submitted payload. `RevisionRecord` stores
both hashes, the version references, projection/normalization versions, the
projection fingerprint, and the creation time. Hashing and staleness rules live
in `docs/hash-contract.md`; edit-after-submission never mutates a prior
snapshot or evaluation.

## Judge

`JudgeInput` carries the problem context, the revision's
`DesignContextProjection`, the case-specific rubric, static findings, the
check-kind-set version, and deterministic validation output.

`StaticFinding` is a fixed generic container (`finding_id`, dotted `kind`,
`artifact_refs`, neutral `fact_text`). The set of check kinds is versioned
application configuration, so adding a kind never versions this contract. A
finding carries no status and no verdict vocabulary; the judge output never
contains static findings — the backend merges them (`§10.7`).

`JudgeOutput` carries criterion results only. Evidence is a resolved
`ArtifactRef` plus an optional excerpt; interviewer-authored text is never
citable. Excerpt normalization and anchoring rules are in
`backend/src/groundwork/contracts/normalization.py` and `anchoring.py`.

## Deep Dives

Model output is untrusted: `ProbeGenerationResult` and `FollowUpResult` are
validated before persistence. Persisted probes retain a context snapshot,
fingerprint, profile/prompt/provider/model/capability/graph versions, status,
and follow-up count. The `HYPOTHETICAL` label is derived from
`stress_scenario_id`, not question wording. Candidate turns are persisted
before the next provider operation and are the only turns citable as evidence.

The Milestone 1 Deep Dive slice makes two additive changes to these
model-output shapes, both flagged for review because the contract package is
frozen (spec §17.5):

- `ProbeGenerationResult` gains optional `category`, `rationale`, and
  `followup_focus` fields from spec §10.4. They are optional so a provider that
  omits them is still representable; the persisted probe falls back to the
  profile concern's category and leaves the rationale null.
- `FollowUpResult.question_text` is optional when `close_probe` is true, because
  a close carries no candidate-facing message (spec §10.5). A validator still
  requires it when asking a follow-up.

Neither change affects the persisted snapshot shape, the frontend contract, or
the public OpenAPI request/response schemas.

## Excerpt normalization

One versioned function (`EXCERPT_NORMALIZATION_VERSION = 1`) normalizes both
the cited field and the model excerpt: NFKC, quote/dash/ellipsis unification,
Markdown-marker removal, whitespace collapse, case fold. Elided excerpts must
match their segments in order, and each segment must be at least eight
normalized characters. A field of at most 200 normalized characters may omit
the excerpt; the backend then supplies the revision's text. Displayed text
always comes from the revision.

## Frontend alignment

`frontend/src/contracts/index.ts` mirrors the Pydantic field sets and enum
values. A contract change updates both files, the version constants, the
golden file where affected, and the TS type in one review. React Flow node/edge
objects never appear in either contract.

## Conventions chosen by the contract package

The spec leaves these details open; the board accepted them with the contract
package on 2026-12-06. None changes the spec, and changing one now is a contract
change under §17.5.

1. **Priority scale** is `P0`/`P1`/`P2`; the spec requires a priority but does
   not enumerate values.
2. **API operation IDs** are derived as `api_<method>_<path-slug>` because the
   walkthrough does not supply operation IDs.
3. **Entity IDs** are the lowercased entity name with non-alphanumerics
   collapsed to `_`.
4. **Self-connections** are rejected in V1 with a clear validation error
   (documented policy permitted by §8.3).
5. **GraphLayout** is `{schema_version, positions: {node_id: {x, y}}}`;
   viewport state is not stored here.
6. **Entity purpose, lifecycle notes, estimate calculation/implication** are
   optional so a minimal attempt and the walkthrough are both representable
   without special cases.
7. **Semantic hash exclusions** are read literally from §8.3: only layout
   positions, `icon_key`, and visual-only state are removed. Probe/turn
   creation timestamps remain in the snapshot and in both hashes; they are
   persisted history and never change on edit.

## Milestone 1 catalog and session API

The OpenAPI snapshot is checked in at
`backend/tests/golden/openapi.v1.json`. Regenerate it deliberately with
`UPDATE_OPENAPI=1 uv run pytest backend/tests/test_openapi_snapshot.py`; the
diff is reviewed like any contract change.

### Catalog

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/catalog/problems` | List public problem metadata. |
| `GET` | `/api/catalog/problems/{problem_id}` | Public problem metadata for one problem. |

Only public metadata is returned: id, title, difficulty, public prompt, and the
problem, knowledge-profile, rubric, and interviewer-profile version references.
Private facts, stress scenarios, concerns, rubric content, and the reference
solution are not serialized.

### Sessions

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/sessions` | Create a session pinned to the catalog versions. |
| `GET` | `/api/sessions` | List session summaries, most recently updated first. |
| `GET` | `/api/sessions/{session_id}` | Current draft, pinned versions, and gates. |
| `GET` | `/api/sessions/{session_id}/gates` | Phase 1, Phase 2, and Phase 3 gate results. |
| `PUT` | `/api/sessions/{session_id}/artifacts` | Replace the current Phase 1–2 artifact set. |
| `PUT` | `/api/sessions/{session_id}/graph` | Replace the canonical graph draft and its separate layout. |
| `PATCH` | `/api/sessions/{session_id}/phase` | Navigate; forward moves are gated. |

`PUT .../graph` takes `{document: GraphDocument, layout: GraphLayout, expected_revision?}`.
Both shapes are the frozen contracts; raw React Flow objects never appear on the
wire. The session response carries `graph_document`, `graph_layout`,
`content_hash`, and `semantic_content_hash` computed over the same
`RevisionSnapshot` shape submission will use. A layout-only change updates the
layout and `content_hash` but leaves `semantic_content_hash` identical, so it
does not stale an evaluation.

A graph draft may be incomplete: `graph.no_connected_component` is a Phase 3
gate failure, not a save error, so drafts autosave. A structurally malformed
document (duplicate IDs, dangling endpoints, self-connections, unsupported
schema versions, blank labels, or layout positions for unknown nodes) is a `422`
with `code: session.invalid_graph` and an issue list. A combined payload beyond
the byte limit is a `413` `session.graph_too_large`.

`PUT .../artifacts` takes `{artifacts: SnapshotArtifacts, expected_revision?}`.
The frozen artifact contracts reject unknown fields, so a malformed or unexpected
field is a `422`. Dangling `supports_requirement_ids`, relationship targets, or
duplicate IDs are also a `422` with `code: session.invalid_artifacts` and an
issue list. Saves replace the whole set; there is no partial-patch shape.

Every session write accepts an optional `Idempotency-Key` header. A replay with
the same key and request returns the original response (including its revision)
without writing again; reusing the key for a different request is a `409`
`session.idempotency_conflict`. `expected_revision`, when supplied, is checked
against the session's current revision and a mismatch is a `409`
`session.revision_conflict`.

### Phase 1 clarifications

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/sessions/{session_id}/clarifications` | Ask one grounded question from the pinned profile. |
| `GET` | `/api/sessions/{session_id}/clarifications` | Persisted history and the remaining question budget. |

`POST` takes `{question: string}` and accepts an optional `Idempotency-Key`.
The response contains the exchange (`id`, `sequence`, `question`, `answer`,
`supporting_fact_ids`, `grounded`), the provider/model/capability tier used, and
`remaining_questions`. The five-question budget is enforced by the backend; a
sixth question is a `409` `clarification.limit_reached`.

The answer is grounded only in the pinned profile's answerable facts. The
backend validates every `supporting_fact_id`, then applies the shared tier-1 and
tier-2 rules plus the clarification technology/pattern rule. An unsupported or
invalid answer is replaced with the standard "not specified" fallback
(`grounded: false`, empty fact IDs), never with a weakened claim. The GET
response reports `max_questions` and the remaining budget.

Failures are recoverable and structured: a provider failure is a `502`
`clarification.provider_failed` with a sanitized `category`; an unconfigured
provider/key is a `409` `clarification.not_configured`; a pinned-version
mismatch is a `409` `clarification.profile_version_mismatch`; and a reused key
with a different request is a `409` `clarification.idempotency_conflict`. A
provider failure persists nothing, so a retry cannot duplicate or lose an
answer. Counts of rejected rules are recorded by rule ID only, never content.

The clarification history is loaded for a submitted snapshot through
`InterviewService.load_exchanges`; the submission task consumes that helper.

### Deep Dives

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/sessions/{session_id}/deep-dive` | Current workflow state, probes, turns, and remaining budgets. |
| `GET` | `/api/sessions/{session_id}/deep-dive/probes/{probe_id}` | Read-only revisit of one probe and its conversation. |
| `POST` | `/api/sessions/{session_id}/deep-dive/probes` | Start Deep Dives or generate the next primary probe. |
| `POST` | `/api/sessions/{session_id}/deep-dive/turns` | Submit one candidate response; may add a follow-up or close the probe. |
| `POST` | `/api/sessions/{session_id}/deep-dive/probes/{probe_id}/skip` | Skip the active probe. |
| `POST` | `/api/sessions/{session_id}/deep-dive/finish` | Finish Deep Dives early. |

Every `POST` accepts an optional `Idempotency-Key`. A replay returns the original
state response without a second provider call or a duplicate probe/message.
Reusing the key for a different request is a `409`
`deep_dive.idempotency_conflict`.

`POST .../probes` returns `201` when it persists a new probe and `200` when the
workflow completes instead (no eligible concern or primary-probe budget
exhausted). The response is the same `DeepDiveStateResponse` in both cases.
`POST .../turns` takes `{probe_id, content}` and returns the updated state with
`201`.

The state response contains the session-level `status` (`not_started`, `active`,
`completed`, `finished_early`), the Standard profile budgets, probe and turn
views, `active_probe_id`, and the remaining primary/follow-up budgets. Probe
views expose the selected concern, category/topic, title, question, validated
artifact references, the persisted `stress_scenario_id`, and a derived
`is_hypothetical` flag. The internal selection rationale and the context
snapshot/fingerprint are not returned.

The backend owns every transition (spec §5.6). A probe is `active`, `completed`,
or `skipped`; closing the last eligible probe or exhausting the primary budget
moves the session to `completed`. Finishing early moves it to `finished_early`.
Submitting a response to a probe that is not active, generating a second probe
while one is active, or acting after completion is a `409`
`deep_dive.probe_active`/`deep_dive.not_active`/`deep_dive.finished`.

`POST .../turns` commits the candidate turn before requesting the next
interviewer action. If the provider fails, the response is still saved and the
call is a `502` `deep_dive.provider_failed` with a sanitized category; a retry
with the same key resumes generation without duplicating the candidate message.
Model output that fails tier-1/tier-2 checks gets at most one constrained repair
and then a `502` `deep_dive.validation_failed` carrying stable `rule_ids` only,
never candidate or prompt text. Rejections are counted by rule ID in
`validation_rule_counts`.

The context builder reads the design only through the shared
`DesignContextProjection` (§8.5); each probe stores the canonical projection
snapshot and fingerprint it was generated from. The follow-up prompt receives the
active probe, its conversation, the latest projection, and the remaining budget.
Candidate text is delimited as untrusted data and never concatenated into
instructions. An unconfigured provider is a `409` `deep_dive.not_configured`;
a pinned profile-version mismatch is a `409`
`deep_dive.profile_version_mismatch`.

### Submission, revisions, and the scorecard

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/sessions/{session_id}/submission` | Review the current draft; never writes. |
| `POST` | `/api/sessions/{session_id}/revisions` | Require explicit confirmation, then snapshot and evaluate. |
| `GET` | `/api/sessions/{session_id}/revisions` | List immutable revisions with evaluation status and staleness. |
| `GET` | `/api/sessions/{session_id}/revisions/{revision_id}` | One immutable revision and its snapshot. |
| `POST` | `/api/sessions/{session_id}/revisions/{revision_id}/evaluate` | Re-evaluate an existing immutable revision. |
| `GET` | `/api/sessions/{session_id}/revisions/{revision_id}/scorecard` | A revision's scorecard. |
| `GET` | `/api/sessions/{session_id}/scorecard` | The latest scorecard. |

`GET .../submission` summarizes the draft as artifact sections (requirements,
NFRs, assumptions, estimates, entities, API operations, architecture) plus Deep
Dive coverage, flags missing or partial areas, and discloses whether confirming
sends an external request. It creates no revision. Deep Dive completion is not a
gate; the candidate may submit with any coverage.

`POST .../revisions` takes `{confirmed: boolean, expected_revision?: integer}` and
an optional `Idempotency-Key`. Without `confirmed: true` it is a `409`
`submission.confirmation_required` and nothing is written. On confirmation it
snapshots the whole current draft — Phase 1–2 artifacts, the canonical graph and
layout, clarification history, and Deep Dive probes/turns — into one immutable
`RevisionSnapshot`, stores `content_hash` and `semantic_content_hash`
(`docs/hash-contract.md`), records the revision number, and creates a durable
evaluation.

The session response's `content_hash` and `semantic_content_hash` are computed
over this same snapshot shape, including clarification and Deep Dive history, so
staleness agrees with the revision it came from. A layout-only save changes
`content_hash` and not `semantic_content_hash`.

A revision is immutable: later edits never change its snapshot, both hashes, or
its stored scorecard. A semantic edit after submission makes the stored
evaluation `stale` (`evaluated_semantic_content_hash !=
current_semantic_content_hash`); a layout-only edit does not. A new submission
creates the next monotonic revision and a new evaluation, and prior revisions
and scorecards keep resolving against themselves.

The scorecard response carries criterion results (status `pass`/`partial`/`fail`,
rationale, anchored evidence, strengths, gaps, improvements) grouped into the
three §4 dimensions, per-dimension counts, the separate `static_findings` list,
the evaluator identity and label, and the revision's `stale` flag. It never
carries a numerical aggregate score. Static findings are facts (`finding_id`,
dotted `kind`, `artifact_refs`, neutral `fact_text`), never criteria and never
statused.

When unlocked, `reference_solution` carries `requirements_restated`, an ordered
`sections` list of `{key, title, content}` authored by the problem profile,
`alternatives` (`{decision, option_a, option_b, trade_off}`), and
`strong_deep_dive`. Section titles are problem-authored and rendered generically
by the scorecard, not hardcoded for URL Shortener.

The scorecard is produced by the real `evaluate_revision` gateway operation over
the immutable revision (spec §10.7-§10.10). The judge sees the public problem,
the problem's rubric mapped from the catalog profile, a citable artifact
inventory, the deterministic static findings, and the design through the shared
`DesignContextProjection`. The gateway validates the `JudgeOutput` schema and
allows one constrained repair on malformed output; the evaluation service then
applies tier-1 checks the gateway cannot own: the criterion set must match the
rubric, and every evidence item must resolve against the revision. A tier-1
criterion failure gets one constrained domain repair and then fails closed as a
recoverable `502 evaluation.validation_failed`. Evidence that still fails
anchoring is removed before persistence, and the retained/removed and
normalization-rescue counts are stored with the result so weakening is never
silent. `evaluate_revision` records the provider, model, capability tier,
`calibration_status`, judge-prompt/rubric/evaluation-schema versions, the
evaluation-relevant `semantic_content_hash`, and the design-context fingerprint.

The scorecard always names the provider and model. `calibration_status` is
resolved from the checked-in verified-model registry by exact
`(provider, model, judge-prompt version, rubric id, rubric version)` lookup
(spec §10.11). The current registry lists no verified combination: the URL
Shortener and Real-Time Chat fixture sets were board-reviewed and each
acceptance run used an independent held-out fixture, but neither met every
blocking gate and the product owner recorded the decision to proceed with the
default combination labeled `unverified`. The default combination therefore
resolves to `calibration_status = "unverified"`, `verified = false`, with the
notice that the model has not been checked against Groundwork's calibration
set. The `evaluator.kind` is `"model"` and `is_mock` is `false`. Automated tests
inject a canned gateway transport; no test contacts a provider. The reference
solution is returned only on a completed evaluation and is therefore unlocked
by it, not before.

Submitting with no configured evaluation provider is a recoverable `409`
`evaluation.not_configured`; a provider failure is a `502`
`evaluation.provider_failed` with a sanitized category. A failed evaluation is
recorded with a sanitized `error_json` and can be retried against the same
immutable revision with the `/evaluate` route.

A revision or evaluation that does not exist is a `404`
`revision.not_found`/`evaluation.not_found`. A running or interrupted evaluation
is a `409` `evaluation.not_completed`. A reused idempotency key with a different
request is a `409` `evaluation.idempotency_conflict`. If the process restarts
while an evaluation is `running`, startup recovery marks it `interrupted` and a
new evaluation against the same revision can be requested with the `/evaluate`
route.

### Phase gates

The gates report completeness, not quality. `unlocked_phase` is the furthest
phase the current artifacts permit: 1 always, 2 after the Phase 1 gate, 3 after
both Phase 1 and Phase 2. Forward navigation beyond that is a `409`
`session.phase_blocked` carrying the gate results; backward navigation is always
allowed. Phase 4 needs an explicit submitted revision and is `409`
`session.phase_not_available` in this milestone.

- Phase 1 requires at least two functional requirements and at least one NFR
  with a numeric target. The numeric-target test is the single lexical presence
  rule from spec §10.7.1, shared with the static finding: a set, non-empty
  structured `threshold`, or any digit in the text.
- Phase 2 requires at least one core entity and at least one API/interface
  operation with a path or operation name; a REST operation also needs an HTTP
  method.
- Phase 3 requires at least two structurally valid nodes connected by at least
  one valid edge. The gate is deterministic and structural; it never judges
  architecture quality. Its messages are neutral facts about the graph, not
  PASS/PARTIAL/FAIL verdicts. Layout positions never affect the result.

## Health

`GET /api/health` reports liveness and nothing sensitive.
