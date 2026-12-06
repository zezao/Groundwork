# Walkthrough material

Walkthrough material for Milestone 0 contract checks and as a seed for the URL Shortener
calibration fixtures (§10.11). Not calibration fixtures; not subject to the held-out rule.

## Purpose

The material serves two Milestone 0 concerns:

1. Contract representability: the frozen narrow contracts (artifact schemas, `GraphDocument`,
   revision snapshot payload, judge output) must be able to represent `example.md`.
2. Tier-1/tier-2 "read as written" checks over `walkthrough.md`, wired into the continuous
   test suite rather than run as a one-time gate.

The question "is the artifact workload tolerable for a human?" is **not** answered here.
It is deferred to Checkpoint B (§16.1) and recorded there.

## Files

| File | What it is |
|---|---|
| `example.md` | A competent-but-flawed URL Shortener submission. Deliberately has gaps a reader should catch. |
| `walkthrough.md` | Mocked interview probes, a candidate answer to one, and a mocked scorecard whose evidence excerpts quote `example.md` verbatim. Also contains the consistency-audit checklist used for the Milestone 0 contract and tier-1/tier-2 checks. |

## Committing

Commit `README.md`, `example.md`, `walkthrough.md`, and `workload-probe.md` (written by the owner during Milestone 0; see spec §16.1).

## Relationship to calibration fixtures

`example.md` and `walkthrough.md` are a useful **starting draft** for the URL
Shortener calibration fixtures (§10.11). Before being treated as fixtures they must
be human-reviewed and expanded with the required classes (Mediocre, Broken,
Unconventional-but-valid, Adversarial), with one held out. Until then they are
walkthrough material only.

## Before running

`example.md` and `walkthrough.md` are checked against the shipped URL Shortener
problem profile: declared facts, baseline workload numbers, concern IDs, and
stress-scenario values must match it. The profile
(`backend/src/groundwork/catalog/data/url_shortener.json`) is authoritative; the
walkthrough references fact `F_POPULAR_LINK_RATE` and scenario `SS_HOT_LINK`.
