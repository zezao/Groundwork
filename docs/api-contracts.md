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

## Health

Milestone 0 exposes only `GET /api/health`, which reports liveness and nothing
sensitive.
