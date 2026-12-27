# 0008 — Judge rubric version 2: observable status boundaries

- Status: **Proposed** (the board accepts it by merging the pull request that
  adds this record, per spec §17.5)
- Date: 2026-12-27
- Owner: Backend Engineer

## Context

Judge prompt version `2` (ADR 0007) fixed a decision order per criterion and
the absent-work rule. On the real `deepseek/deepseek-flash` provider it removed
most expectation disagreements, but the Stability gate still failed for both
problems on the version `1.0-draft` rubrics.

A fresh N = 5 baseline on prompt version `2` with the PR #67 reliability
configuration (65,536-token budget, 300 s timeout) completed all 40
evaluations with no provider failures. Ordering, Agreement (URL Shortener
98.6%, Real-Time Chat 99.2%), and Evidence Integrity passed, but Stability
failed:

- URL Shortener: `us_strong` and `us_unconventional` `arch.consistency`
  (3 pass / 2 partial each); `us_mediocre`
  `scope.assumptions_clarifications` (3 partial / 2 pass); `us_broken`
  `scope.assumptions_clarifications` (3 partial / 1 fail / 1 pass). Outliers
  outside the accepted set: `us_mediocre` `data.api_coverage` returned pass
  once, and `us_broken` `scope.requirement_focus` returned pass once.
- Real-Time Chat: `rtc_mediocre` `arch.reliability_reconnect` (3 fail / 2
  partial); `rtc_broken` `scope.assumptions_clarifications` (3 partial / 2
  pass, both outside the accepted set); `rtc_unconventional`
  `arch.reliability_reconnect` (3 pass / 2 partial).

The cause is overlapping status definitions, not one fixture. For example,
`partial: minor drift` was not distinguishable from `pass: IDs and claims line
up` or `fail: material contradictions`; `fail: no failure or reconnect
handling` overlapped `partial: mentions reconnect but omits replay`; and
`partial: some assumptions missing or a clarification contradicts a fact`
overlapped both other statuses.

## Decision

Raise both rubrics to version `2.0-draft` with observable, mutually exclusive
boundaries. Only the pass/partial/fail wording changes; criterion IDs,
dimensions, evidence expectations, fixtures, expectations, gates, prompt
version, schema, validation, and repair budget are unchanged.

The boundary rules apply to every edited criterion:

- **Requirement focus:** pass names every prompt capability explicitly
  (present or explicitly deprioritized); partial is a missing capability or
  missing priorities; fail is fewer than two FRs, a missing core flow, or
  prescribed implementation.
- **Assumptions:** pass states a position for each listed unspecified area
  (or explicitly puts it out of scope); partial leaves one unstated but states
  nothing contradictory; fail contradicts a declared fact or stated
  requirement, including an assumption that rejects a core required behavior.
  Asking no clarifications is allowed.
- **Capacity:** pass is correct math tied to a design choice; partial is
  correct within an order of magnitude but disconnected; fail is an
  order-of-magnitude error or contradiction.
- **Entities:** pass has the core entities, primary keys, and required
  uniqueness/ordering constraints; partial misses one of those or a model;
  fail has no usable primary identifier or cannot store the records.
- **API coverage:** pass links every operation to existing FRs and every FR to
  an operation; partial has all core operations with a missing support link;
  fail is a missing core operation or no recorded coverage.
- **Contract semantics:** pass states all required semantics; partial omits
  some without stating anything unsafe; fail states an explicitly unsafe or
  contradictory contract.
- **Requirement support / delivery path:** pass has all core paths and
  ordering authority consistent with APIs; partial has connected graph edges
  but an absent or unclear durable append, ordering authority, responsibility,
  or NFR; fail has no graph edge at all connecting a core flow or a graph that
  contradicts an API. A weak or implicit edge when the components are
  connected is partial, not fail.
- **Bottleneck / fan-out scaling:** pass identifies and addresses every
  required scaling concern; partial identifies the concern and names a
  mitigation but leaves a required mitigation absent or insufficient (for
  Real-Time Chat any scaling step, even an insufficient one such as adding
  servers or a bigger machine, is partial); fail shows no awareness and no
  mitigation at all (URL Shortener also treats explicit rejection or a single
  unbounded process as fail).
- **Reliability and reconnect:** pass covers node/gateway failure, reconnect
  backoff or storm control, cursor resume/replay, duplicate suppression, and
  bounded presence cleanup (stateless nodes or failover both qualify); partial
  has at least one explicitly defined recovery mechanism but misses a required
  part; fail has no concrete mechanism, counts connect/disconnect presence
  cleanup without a TTL as absent, or loses acknowledged messages.
- **Deep Dive reasoning:** pass is concrete, acknowledges failure modes, and is
  coherent with design changes; partial has candidate reasoning that is present
  and coherent with the submitted design but shallow, incomplete, or defending a
  defect; fail has no candidate reasoning or reasoning that contradicts the
  candidate's own design or graph.
- **Cross-artifact consistency:** pass resolves all IDs, support links, and
  core behavior; partial has a missing API support link or a dangling
  ID/field reference; fail has opposite claims about core behavior or a
  requirement that contradicts a declared fact.

`scope.nfr_measurability` and URL Shortener `arch.deep_dive_reasoning` showed
no vote dispersion in the baseline and are unchanged; Real-Time Chat
`arch.deep_dive_reasoning` was later sharpened with the same consistency rule
when its boundary split on the broken fixture. No definition names a fixture or
fixture artifact; the wording is stated in terms of observable properties of a
submission. No expectation needed to change: every expected status set remains
compatible with the sharpened boundaries.

## Consequences

- Registry entries keyed to rubric version `1.0-draft` stop matching an
  evaluation and remain as the record of earlier reports. New unverified
  entries are added for rubric version `2.0-draft` with prompt version `3`
  (ADR 0009), linking the real-provider reports. Nothing becomes `verified`;
  the fixtures remain agent-authored with no held-out fixture used.
- Both the current `2.0-draft` profiles and the archived `1.0-draft` profiles
  stay bundled; pinned sessions resolve their exact pinned versions so older
  sessions can still finish work and read completed scorecards.
- Both problem sets are re-calibrated on the real provider. Held-out fixtures
  are not read or tuned against.
- This ADR and the rubric edits are frozen-contract changes reviewed by the
  board under spec §17.5. Prompt version `3` supplies the literal boundary
  tie-breakers in ADR 0009; no gate value is loosened by this decision.
