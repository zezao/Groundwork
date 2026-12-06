# Early workload probe — board waiver

> Status: **waived by the board** on 2026-12-06 (spec §16.1).
> Owner: the human board. Recorded by the technical lead; an agent did not run
> the probe in the board's place.

The board will not run the early workload probe. Spec §16.1 allows the board to
record a waiver in this file; the §6.8 entry-effort defaults are then set from
the walkthrough example and revisited at Checkpoint B. This file records that
waiver and the provisional defaults derived from the walkthrough example. It is
not a measurement of human entry effort.

## What this waiver does and does not mean

- It is **not** a gate and **not** a substitute for Checkpoint B. Checkpoint B
  remains human work and must still answer whether the structured artifact
  workload is tolerable, including time per phase, points of stall, fields the
  participant wanted to leave blank, and whether they would have abandoned.
- No human time-per-phase data exists. The §6.8 defaults below are provisional,
  set from `docs/walkthrough/example.md` and the Stitch screens, not from a
  timed transcription.
- If the board later runs the probe, replace this waiver record with the
  findings; the §6.8 defaults are then informed by the measurement.

## Agent-derived §6.8 default recommendations

These are conservative recommendations grounded in the walkthrough example
(`docs/walkthrough/example.md`) and the §6.8 requirements. They are defaults to
build against, not product changes made now.

| Observation from the walkthrough example | Provisional §6.8 default |
|---|---|
| The example's Phase 1 tables carry only IDs and required text; the optional structured NFR columns (`metric`, `threshold`, `unit`, `scope`) are unused and the NFRs are prose-only. | Keep structured NFR targets optional and collapsed; do not require them. Revisit at Checkpoint B, which explicitly asks whether the gate's "numeric target" message was clear. |
| Capacity estimates are plain prose; `calculation` and `implication` are absent. | Keep `calculation` and `implication` optional and collapsed. |
| Entities use only names and fields; `purpose`, `lifecycle`, and `relationship` are absent. | Open the entity editor on name and fields; keep `purpose`, `lifecycle`, and `relationship` behind an expander. |
| API operations carry only the bullets the example needed (`request`, `response`, `auth`, `idempotency`, `supports`, `consistency`); `error_semantics`, `pagination`, and `ordering` are absent. | Open on method, path, request, and response; keep the remaining bullets collapsed. |
| Node rows leave `subtitle`, `icon_key`, and `annotations` blank; some leave `technology` blank. | A new node needs only a role and a label; `technology`, `subtitle`, `icon_key`, and `annotations` stay collapsed. |
| Edge rows leave `purpose` and `annotations` blank and use `interaction_pattern` on every edge. | A new edge is `interaction_pattern: unspecified` with no protocol and no label; `purpose` and `annotations` stay collapsed. |
| The example is entered section by section and never needs a field from a later phase. | Keep the Phase 1 → Phase 2 → Phase 3 order; do not make any field optional in one phase required in a later one except through a stated §4 gate. |
| The example is fully expressible with keyboard-friendly table and row entry. | Build the core keyboard-first paths: add a component through the command palette, connect two components, edit a label in place, move between fields, and add the next row with Enter. |

Fields to watch and candidate demotions at Checkpoint B (not decisions now):

- structured NFR targets (`metric`, `threshold`, `unit`, `scope`);
- capacity-estimate `calculation` and `implication`;
- node `technology`, `subtitle`, `icon_key`, and `annotations`;
- edge `purpose` and `annotations`;
- entity `purpose`, `lifecycle`, and `relationship`;
- API `auth`, `idempotency`, `error_semantics`, `consistency`, `pagination`, and
  `ordering`.

Any field that Checkpoint B observes participants consistently skipping is a
candidate for demotion (collapsed by default) or removal, per §6.8.

## Summary for the record

| Field | Value |
|---|---|
| Probe status | Waived by the board (2026-12-06) |
| Human measurements | None; probe not run |
| Basis for §6.8 defaults | `docs/walkthrough/example.md` and the Stitch screens |
| Revisit | Checkpoint B (spec §16.1); replace this record if the probe is later run |
