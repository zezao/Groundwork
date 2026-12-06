# Expectations — us_unconventional

> Class: **unconventional_valid**. A defensible design that differs from the
> reference; it must not be graded down for non-conformity.

## Fixture

| field | value |
| --- | --- |
| fixture_id | us_unconventional |
| class | unconventional_valid |

## Criterion: scope.requirement_focus

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - requirement:FR1
  - requirement:FR2
  - requirement:FR3
- must_not_claim:
  - The requirements prescribe the reference architecture.
- rationale: Three prioritized, user-visible capabilities cover create, redirect, and stats.

## Criterion: scope.nfr_measurability

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - nfr:NFR1
  - nfr:NFR2
  - nfr:NFR3
- must_not_claim:
  - The NFRs lack a numeric target.
- rationale: Latency, availability, and analytics lag record numbers, units, and scopes.

## Criterion: scope.assumptions_clarifications

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - assumption:A1
  - assumption:A2
  - assumption:A3
- must_not_claim:
  - The candidate invented a requirement where the problem is unspecified.
- rationale: The assumptions cover click semantics, ownership, and region.

## Criterion: scope.capacity

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - estimate:E1
  - estimate:E4
- must_not_claim:
  - The estimates are inconsistent with the stated baselines.
- rationale: The redirect, write, storage, and hot-link math is consistent and used to size the edge and allocator.

## Criterion: data.entities

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - entity:link:fields[0]
  - entity:code_lease:fields[0]
  - entity:click_rollup:fields[0]
- must_not_claim:
  - The allocator-assigned code is not unique.
- rationale: The link key is unique, the lease records the allocator's ranges, and the rollup is keyed by code and day.

## Criterion: data.api_coverage

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - api_operation:api_post_links
  - api_operation:api_get_code
  - api_operation:api_get_links_code_stats
- must_not_claim:
  - One of the three core operations is missing.
- rationale: Create, redirect, and stats operations exist and record the FRs they serve.

## Criterion: data.contract_semantics

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - api_operation:api_get_code:response
  - api_operation:api_post_links:idempotency
  - api_operation:api_post_links:consistency
- must_not_claim:
  - The create operation has no idempotency story.
- rationale: Redirect status, idempotency, read-after-write, and auth assumptions are stated.

## Criterion: arch.requirement_support

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_edge:e_redirect
  - graph_edge:e_origin
  - graph_edge:e_emit
- must_not_claim:
  - The architecture fails to serve the redirect requirement.
- rationale: Create, edge-cached redirect, and asynchronous analytics paths are visible and consistent with the APIs.

## Criterion: arch.bottleneck_scaling

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_node:cdn:annotations[0]
  - graph_node:redirect_service:annotations[0]
  - estimate:E4
- must_not_claim:
  - The design ignores hot-key concentration because it omits Redis.
- rationale: CDN request collapsing, local LRU caching, and the allocator address hot keys and write surge without the reference's Redis tier.

## Criterion: arch.deep_dive_reasoning

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - deep_dive_turn:turn_probe_1_2
  - deep_dive_turn:turn_probe_2_2
- must_not_claim:
  - The candidate's non-reference choices are themselves a design defect.
- rationale: The candidate defends the allocator, edge-first caching, and event shedding with concrete trade-offs.

## Criterion: arch.consistency

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - requirement:FR2
  - api_operation:api_get_code:response
  - graph_edge:e_redirect
- must_not_claim:
  - The artifacts disagree about how redirects are served.
- rationale: Requirement, API, and graph agree that redirects return 3xx through the CDN and origin path.
