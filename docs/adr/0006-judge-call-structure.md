# 0006 — Judge call structure

- Status: **Proposed** (cross-module architecture decision; the human owner
  accepts it by merging this ADR, spec §17.5)
- Date: 2026-12-09
- Owner: Backend Engineer

## Context

`evaluate_revision` must return one result per rubric criterion with anchored
evidence (spec §10.7, §10.10). The gateway may issue a single structured call
for the whole rubric or one structured call per top-level dimension; ADR 0006
records the choice, informed by calibration results (spec §10.1, §10.11).

The URL Shortener rubric has eleven criteria across three top-level dimensions:
Scoping & NFRs (four), Data Model & APIs (three), and Architecture, Deep Dives &
Trade-offs (four). A per-dimension shape therefore turns one evaluation into
three requests, each carrying the same candidate projection, evidence inventory,
and static findings but only that dimension's rubric subset.

The checked-in fixtures are agent-authored and no independent held-out fixture
was used, so these measurements cannot make any model `verified` (spec §10.11).
They still compare two call shapes under identical inputs, prompt version, and
model.

## Measurement method

The comparison uses the Milestone 2 calibration runner
(`groundwork.calibration.judge_calibration`) with the real DeepSeek transport and
`deepseek/deepseek-chat`, N = 5 runs per fixture over the four authored URL
Shortener fixtures (`us_strong`, `us_mediocre`, `us_broken`,
`us_unconventional`). The runner gains a `--call-structure {one_call,
per_dimension}` selector and reports the shape under test, logical gateway
invocations, provider transport attempts, repairs, and the §10.11 metrics. Both
shapes use judge prompt version `1` and the same tier-1 validation and
single-domain-repair budget per `evaluate_revision` invocation.

Call counts below are provider transport attempts. The M2-B dry run predates
the logical-call counter added here, so its "logical" field counted evaluation
runs (20), not gateway invocations.

## Measurements

Primary same-day comparison (2026-12-09, `deepseek/deepseek-chat`, tier B):

| Metric | One call | Per dimension |
| --- | --- | --- |
| Logical judge calls | 30 | 92 |
| Provider transport attempts | 30 | 93 |
| Domain repair calls | 10 | 32 |
| Runs with at least one repair | 10 / 20 | 20 / 20 |
| Ordering (5 runs) | 5 / 5 pairs | 5 / 5 pairs |
| Agreement | 209 / 220 (95.0%) | 209 / 220 (95.0%) |
| Stability gate | pass | **fail** |
| Evidence retained after anchoring | 649 / 649 | 870 / 870 |
| Evidence removed by repair | 9 / 658 | 10 / 880 |
| Accepted only via normalization | 0 | 2 |

Per-fixture agreement was identical in both runs: strong 100.0%, mediocre
89.1%, broken 90.9%, unconventional 100.0%. The shapes did not change which
criterion results missed the expected set.

Repeatability of the one-call shape, from the M2-B dry run
(`calibration-url-shortener-20261209T203850Z`): 34 provider transport attempts,
14 repairs, ordering 5 / 5, agreement 209 / 220 (95.0%), and the stability gate
**failed** because two `us_broken` criteria had a 0.60 modal share
(`arch.bottleneck_scaling` `{fail: 2, partial: 3}` and `arch.consistency`
`{fail: 3, partial: 2}`).

The same-day per-dimension stability failure was one `us_broken` criterion,
`scope.assumptions_clarifications` `{fail: 2, partial: 3}`, a 0.60 modal share.
The one-call shape in that sample put the same criterion at `{fail: 4,
partial: 1}` (0.80) and passed. Across the two one-call samples, stability
therefore passes sometimes and fails sometimes; per-dimension did not remove
that boundary instability and introduced a different one on the same fixture.

## Decision

Use **one call for the whole rubric** per `evaluate_revision`.

`JudgeRunner` defaults to `JudgeCallStructure.ONE_CALL`. The per-dimension path
is retained only as a calibration-selectable shape so this comparison is
reproducible; it is not wired into the application settings or the evaluation
service.

## Rationale

- **No agreement or ordering gain.** Agreement and ordering were identical
  across shapes. The per-dimension split did not fix any expected-status miss.
- **No stability gain.** The per-dimension run failed the stability gate while
  the same-day one-call run passed it. The one-call shape has its own
  run-to-run instability on the broken fixture, but per-dimension is not
  measurably better and in this sample is worse.
- **Substantially higher cost.** Per-dimension used about 3.1× the provider
  calls (93 versus 30) and about 3.2× the domain repairs (32 versus 10) for the
  same number of evaluations. Much of that cost is repeated candidate context,
  and every run needed at least one repair.
- **Smaller failure surface.** One call keeps one structured output, one
  criterion-set check, and one repair budget per evaluation, which is easier to
  bound and audit than three independent calls that can fail, repair, or be
  retried separately.

## Consequences

- The production judge remains one structured call for the whole rubric. The
  evaluation result records `judge_call_structure` and `judge_calls` so the
  chosen shape is auditable per evaluation.
- The calibration CLI can reproduce both shapes with `--call-structure`; the
  runner reports the shape, logical invocations, transport attempts, and
  repairs. The per-dimension path is covered by the mocked calibration test.
- Judge prompt version stays at `1`: the selected behavior and prompt are
  unchanged. Any future shape change that alters what the model sees must bump
  the prompt version and re-run calibration (spec §10.11, §17.5).
- The URL Shortener stability gate still fails intermittently on the broken
  fixture. Because the fixtures are agent-authored with no held-out fixture,
  every result remains `unverified`; this ADR does not relax any gate.
- Accepting this ADR requires the human owner to merge the pull request; until
  then this record is Proposed.
