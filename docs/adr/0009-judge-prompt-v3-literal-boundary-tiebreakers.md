# 0009 — Judge prompt version 3: literal boundary tie-breakers

- Status: **Proposed** (the board accepts it by merging the pull request that
  adds this record, per spec §17.5)
- Date: 2026-12-27
- Owner: Backend Engineer

## Context

The rubric version `2.0-draft` change (ADR 0008) made the pass/partial/fail
definitions observable, but the first N = 5 real-provider verification round on
prompt version `2` still failed Stability on both problems. Ordering, Agreement
(URL Shortener 98.6%, Real-Time Chat 99.6%), and Evidence Integrity passed; the
remaining splits were status-boundary disagreements:

- URL Shortener: `us_unconventional` `arch.consistency` (3 pass / 2 partial),
  plus one-off outliers on `us_unconventional` `scope.capacity` and
  `us_mediocre` `data.api_coverage` and `arch.bottleneck_scaling`.
- Real-Time Chat: `rtc_mediocre` `data.contract_semantics` (3 fail / 2
  partial), `rtc_broken` `scope.assumptions_clarifications` (3 fail / 2
  partial), and `rtc_broken` `arch.delivery_path` (3 fail / 2 partial), plus
  one `rtc_strong` `arch.delivery_path` fail outlier.

Prompt version `2` gave the order `fail`, then `pass`, then `partial`, but did
not say how to treat an omitted or unspecified detail: some runs inferred a
`fail` from missing information while others treated the same omission as
`partial`, and some runs credited `pass` while a named pass element was absent.
The rubric wording was also tightened in the same iteration (still version
`2.0-draft`, unmerged): omissions default to `partial`, a named but
insufficient scaling mitigation is `partial`, an assumption that rejects a
required behavior is `fail`, reliability `partial` requires an explicitly
defined recovery mechanism, consistency `partial` is limited to a missing
support link or dangling ID, and a weak or implicit graph edge is `partial`
unless a core flow has no connecting edge at all.

## Decision

`JUDGE_PROMPT_VERSION` becomes `"3"`. Rule 3 adds these general tie-breakers
without naming any fixture or problem:

- `fail` requires direct evidence of the stated fail condition; never infer a
  fail from missing information unless the fail condition names that absence.
- `pass` requires direct evidence of every element of the pass condition; if
  any required element is absent, marked not specified, or only implied, the
  criterion cannot pass.
- A missing or incomplete detail is `partial`, not `fail`, unless the fail
  definition names it.
- Do not invent defects or contradictions that the artifacts do not state.

The rest of the prompt, the input, the output schema, validation, and repair
budget are unchanged. No fixture, expectation, gate value, threshold, or held-out
fixture is touched.

## Consequences

- Every registry entry keyed to prompt version `2` or earlier no longer matches
  an evaluation. New unverified entries are added for prompt version `3` with
  rubric version `2.0-draft`, linking the real-provider reports. Nothing becomes
  `verified`: the fixtures remain agent-authored without board review and no
  held-out fixture is used.
- Both problem sets are re-calibrated on the real provider with prompt version
  `3` and rubric version `2.0-draft`. No further paid round is run without
  asking the board first.
- This prompt change is a frozen-contract change reviewed by the board under
  spec §17.5; it does not loosen any gate.
