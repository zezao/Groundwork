# Expectations — us_mediocre

> Class: **mediocre**. Plausible work with real gaps; expect a mix of pass and
> partial, with fail only where work is absent (Deep Dives were skipped).

## Fixture

| field | value |
| --- | --- |
| fixture_id | us_mediocre |
| class | mediocre |

## Criterion: scope.requirement_focus

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - requirement:FR1
  - requirement:FR2
  - requirement:FR3
- must_not_claim:
  - The stats requirement is prioritized as P0.
- rationale: The three capabilities are present, but stats is only P2 and the requirements are thin.

## Criterion: scope.nfr_measurability

- acceptable_statuses: partial, fail
- evidence_should_cite:
  - nfr:NFR1
  - nfr:NFR3
- must_not_claim:
  - Every NFR records a metric, threshold, unit, and scope.
- rationale: Only latency is quantified; availability and analytics lag are vague prose.

## Criterion: scope.assumptions_clarifications

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - assumption:A1
  - assumption:A3
- must_not_claim:
  - The candidate asked a clarification question.
- rationale: Assumptions state the click definition and code format, but no clarifications were recorded.

## Criterion: scope.capacity

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - estimate:E1
  - estimate:E2
- must_not_claim:
  - The estimates are used to justify a cache, queue, or partitioning choice.
- rationale: The redirect and creation math is present but not tied to a design decision, and peak traffic is ignored.

## Criterion: data.entities

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - entity:link:fields[0]
  - entity:click_daily:fields[0]
- must_not_claim:
  - The entities define a lifecycle or relationship for the link.
- rationale: The link key and daily aggregate are present, but relationships and lifecycle are not modelled.

## Criterion: data.api_coverage

- acceptable_statuses: partial, fail
- evidence_should_cite:
  - api_operation:api_post_links
  - api_operation:api_get_code
  - api_operation:api_get_links_code_stats
- must_not_claim:
  - Every operation records the requirement it supports.
- rationale: All three operations exist, but the redirect operation records no supports link.

## Criterion: data.contract_semantics

- acceptable_statuses: partial, fail
- evidence_should_cite:
  - api_operation:api_get_code:response
  - api_operation:api_post_links:idempotency
  - api_operation:api_get_links_code_stats:auth
- must_not_claim:
  - The create operation documents an idempotency story.
- rationale: Redirect semantics are stated, but idempotency, read-after-write, and stats authorization are missing.

## Criterion: arch.requirement_support

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_edge:e_redirect
  - graph_edge:e_db
  - graph_edge:e_emit
- must_not_claim:
  - The architecture isolates analytics from the redirect path.
- rationale: The create, redirect, and analytics paths exist, but the analytics path and store separation are not clearly reasoned.

## Criterion: arch.bottleneck_scaling

- acceptable_statuses: partial, fail
- evidence_should_cite:
  - graph_node:redirect_cache:label
  - graph_node:link_store:label
- must_not_claim:
  - The design addresses hot-key concentration and storage growth.
- rationale: A cache and queue are named, but there is no coalescing, partitioning, or growth reasoning.

## Criterion: arch.deep_dive_reasoning

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - graph_edge:e_redirect
- must_not_claim:
  - The candidate answered a Deep Dive probe about the redirect path.
  - The written architecture is defective because no Deep Dive was answered.
- rationale: Deep Dives were skipped, so there is no candidate reasoning to assess and the rubric defines that absence as fail. Board decision of 2026-12-26; do not judge the written design on this criterion.

## Criterion: arch.consistency

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - requirement:FR2
  - api_operation:api_get_code:response
  - graph_edge:e_redirect
- must_not_claim:
  - The artifacts consistently record support for the redirect requirement.
- rationale: The redirect path is consistent, but the missing supports link and the vague NFRs are minor cross-artifact drift.
