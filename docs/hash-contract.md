# Revision hash contract

Canonical rules: `docs/spec/spec.md` §8.3 (Versioning and hashing) and §9
(Interview revision). Implementation:
`backend/src/groundwork/contracts/hashing.py` and `snapshot.py`.

Two SHA-256 values are computed from one immutable `RevisionSnapshot` payload.

| Hash | Covers | Excludes |
|---|---|---|
| `content_hash` | The complete canonical immutable snapshot, including `GraphLayout` positions, node `icon_key`, and all persisted candidate/interviewer content | Autosave timestamps, request IDs, timer ticks, transient runtime state, projection versions, excerpt-normalization version |
| `semantic_content_hash` | Evaluation-relevant content: artifacts, semantic `GraphDocument` fields, clarifications, Deep Dive conversation/profile metadata, and the five hash-input version references | Everything above **plus** `GraphLayout` positions and node `icon_key` |

A pure node reposition changes `content_hash` and not
`semantic_content_hash`, and therefore does not stale an evaluation. An
evaluation stores the `semantic_content_hash` it evaluated; staleness is
`stored_semantic_hash != current_session_semantic_hash`.

## Canonical JSON

`canonical_json` serializes with:

- sorted object keys;
- compact separators (`,` and `:`), no added whitespace;
- UTF-8, `ensure_ascii=False`;
- `allow_nan=False`;
- Pydantic models dumped in JSON mode (enums by value, datetimes as ISO 8601).

`golden_json` uses the same canonical ordering with two-space indentation for
reviewable checked-in files.

## Canonical ordering

ID-keyed arrays are sorted so equivalent content in a different insertion order
hashes identically:

- functional requirements, NFRs, assumptions, estimates, entities, API
  operations, and data-flow steps by `id`;
- graph nodes and edges by `id`;
- clarifications by `id`;
- probes by `(order, probe_id)`;
- turns by `(probe_id, sequence, turn_id)`;
- artifact references by `(artifact_type, artifact_id, field)`.

Candidate-authored order **inside** a field is preserved: annotations, entity
fields, keys, relationships, and data-flow step descriptions are not reordered
beyond their stable `id` where one exists.

## Version metadata

The five hash-input references live in `RevisionSnapshot.versions`:

1. problem (ID and version),
2. knowledge profile (ID and version),
3. rubric (ID and version),
4. interviewer profile (ID and version),
5. graph schema version.

The following versions are recorded on the revision record, probe, or
evaluation but are **not** hash inputs, because changing how content is
serialized for a model does not change what the candidate wrote:

- `GraphContextProjection.schema_version`;
- `DesignContextProjection.schema_version`;
- excerpt-normalization version.

A projection version change resets calibration status instead of staling an
evaluation (spec §10.11).

## Exclusions

Never present in the hashed snapshot: autosave timestamps, request IDs, timer
ticks, viewport pan/zoom, selection, hover, focus, temporary highlights, raw
React Flow objects, and environment values. Probe and turn creation timestamps
are persisted history and remain in the snapshot; they do not change on edit.

## Tests

`backend/tests/contracts/test_hashing.py` locks:

- layout-only and icon-only changes alter `content_hash` only;
- a semantic change alters both;
- insertion-order changes do not alter either hash;
- version metadata changes both;
- the semantic payload omits layout and `icon_key`;
- projection and normalization versions are not present in the hash payload.
