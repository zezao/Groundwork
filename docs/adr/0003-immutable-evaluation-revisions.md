# 0003 — Immutable evaluation revisions

- Status: Accepted (board approved the Milestone 0 contract package on
  2026-12-06 per spec §17.5)
- Date: 2026-12-05

## Context

An evaluation must describe exactly what the candidate submitted, and later
edits must never mutate a past revision or evaluation (spec §8.3, §9). Two
different questions need answering:

1. **Integrity.** Is the stored snapshot the same bytes we accepted?
2. **Staleness.** Has evaluation-relevant content changed since a scorecard was
   produced?

One hash cannot answer both: moving a node is a real edit to the saved attempt
but not a change to the architecture a judge assesses. The spec therefore
requires two hashes.

## Decision

Submission creates one immutable `RevisionSnapshot` payload and one
`RevisionRecord`. The payload contains candidate artifacts, `GraphDocument`,
`GraphLayout`, clarification history, Deep Dive probes and turns, and the five
hash-input version references (problem, knowledge profile, rubric, interviewer
profile, graph schema). It contains no autosave timestamps, request IDs, or
timer ticks.

- `content_hash` is SHA-256 over canonical JSON of the complete snapshot,
  including layout positions and node `icon_key`.
- `semantic_content_hash` is SHA-256 over the same canonical snapshot with
  layout positions and `icon_key` removed.
- Canonical JSON uses sorted keys, compact separators, UTF-8, and no NaN.
  ID-keyed arrays are sorted, so equivalent content in a different insertion
  order hashes identically. Candidate order inside a field (annotations, entity
  fields) is preserved.
- `GraphContextProjection` and `DesignContextProjection` versions and the
  excerpt-normalization version are recorded on the revision record but are
  **not** hash inputs.
- An evaluation stores the `semantic_content_hash` it evaluated. Staleness is a
  comparison of that value with the session's current semantic hash.

See `docs/hash-contract.md` for the exact serialization and exclusion rules.

## Consequences

- A pure reposition changes `content_hash` and not `semantic_content_hash`, so
  it never stales a scorecard.
- Accepting the same content twice yields the same hashes.
- A change to how a projection is serialized for a model does not change either
  hash; it bumps the projection version and resets calibration status instead.
- Changing the snapshot field set requires an explicit schema-version decision
  and a migration/compatibility test.
- Evaluation records are append-only; a retry creates a new evaluation against
  the same immutable revision.
