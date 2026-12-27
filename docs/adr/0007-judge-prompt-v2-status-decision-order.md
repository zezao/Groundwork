# 0007 — Judge prompt version 2: one decision order per criterion

- Status: **Proposed** (the board accepts it by merging the pull request that
  adds this record, per spec §17.5)
- Date: 2026-12-26
- Owner: Backend Engineer

## Context

The judge returns `pass`, `partial`, or `fail` for each rubric criterion
(spec §4, §10.8). Real-provider calibration on `deepseek/deepseek-flash` with
judge prompt version `1` failed the Stability gate in every recorded run for
both problems, including when every run completed. On the Mediocre and Broken
fixtures, which sit on the boundary between adjacent statuses, the judge gave
different statuses to the same criterion in different runs: 4 to 7 criteria per
URL Shortener run fell below the 80% modal share, and 3 (`rtc_mediocre`) and 7
(`rtc_broken`) in the Real-Time Chat run. Which criteria split varied between
runs, so the cause is the overlap between the pass, partial, and fail
definitions rather than one defective criterion. The version `1` prompt said
only to judge "against that criterion's pass/partial/fail definitions".

The version `1` prompt also had no rule for work that is absent from the
submission. When Deep Dives were skipped it returned `fail` for
`arch.deep_dive_reasoning` in 22 of 23 completed runs, following the rubric's
own fail definition ("no candidate reasoning"), while both Mediocre expectation
files allowed only `partial`.

## Decision

Judge prompt version `2` changes only the system rules; the input, the output
schema, the tier-1 validation, and the repair budget are unchanged.

1. **Fixed decision order.** For each criterion, test the `Fail` definition
   first; if it is not met, test the `Pass` definition; if that is not fully
   met either, the status is `partial`. Each criterion is decided from its own
   definitions and evidence, never from how another criterion was rated.
2. **Absent work.** When a criterion asks for work the submission does not
   contain, such as Deep Dive reasoning with no candidate Deep Dive turns, the
   same order applies to what was submitted. Absent work meets a fail
   definition that names its absence and never meets a pass definition that
   requires it, and the rationale must say what was not submitted instead of
   calling the rest of the design defective.

`JUDGE_PROMPT_VERSION` becomes `"2"`. The remaining rules are unchanged and are
renumbered.

## Consequences

- Every registry entry keyed to judge prompt version `1` stops matching an
  evaluation, so the default combination resolves to `unverified` until a
  real-provider run on version `2` is recorded (spec §10.11). The registry
  keeps the version `1` entries as the record of the reports measured on that
  prompt and lists one version `2` entry per rubric, unverified, linking its
  real-provider development report.
- Both problems must be re-calibrated on the real provider. The change was
  drafted from the in-repo fixtures and reports only; no agent reads or tunes
  against a held-out fixture.
- The board decided on 2026-12-26 that skipped Deep Dives rate
  `arch.deep_dive_reasoning` as `fail` or `partial`, so the two Mediocre
  expectation files were aligned with the rubric instead of adding a prompt rule
  that forces `partial`.
- This change is not known to fix Stability. It is a hypothesis to be measured;
  if the Stability gate still fails, the next candidates are sharper
  pass/partial/fail wording in the rubrics, which changes the rubric version,
  and a gate-value review by the board, which spec §10.11 permits after the
  first measurements and which must be recorded in the calibration report. No
  threshold is loosened by this decision.
