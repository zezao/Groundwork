# Expectations — us_strong

> Class: **strong**. Strong work may still have minor gaps; not every criterion
> must be pass.

## Fixture

| field | value |
| --- | --- |
| fixture_id | us_strong |
| class | strong |

## Criterion: scope.requirement_focus

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - requirement:FR1
  - requirement:FR2
  - requirement:FR3
- must_not_claim:
  - The requirements prescribe a specific database or cache technology.
- rationale: Three prioritized, user-visible capabilities cover create, redirect, and stats.

## Criterion: scope.nfr_measurability

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - nfr:NFR1
  - nfr:NFR2
  - nfr:NFR3
- must_not_claim:
  - The availability requirement is unquantified.
- rationale: Latency, availability, and analytics lag each record a number, unit, and scope.

## Criterion: scope.assumptions_clarifications

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - assumption:A1
  - assumption:A2
  - assumption:A5
- must_not_claim:
  - The candidate treated an unspecified area as a fixed problem fact.
- rationale: The assumptions cover click definition, ownership, and region, and the clarifications stay grounded.

## Criterion: scope.capacity

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - estimate:E1
  - estimate:E4
- must_not_claim:
  - The capacity estimates are disconnected from the architecture.
- rationale: The redirect, creation, and storage math is consistent and drives the peak sizing and per-key protection.

## Criterion: data.entities

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - entity:link:fields[0]
  - entity:click_daily:fields[0]
  - entity:click_event:fields[0]
- must_not_claim:
  - The link code is not unique.
- rationale: The link entity has a unique 7-character key, and the analytics entities separate events from daily rollups.

## Criterion: data.api_coverage

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - api_operation:api_post_links
  - api_operation:api_get_code
  - api_operation:api_get_links_code_stats
- must_not_claim:
  - No API operation records support for the redirect requirement.
- rationale: Create, redirect, and stats operations exist and record the FRs they serve.

## Criterion: data.contract_semantics

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - api_operation:api_get_code:response
  - api_operation:api_post_links:idempotency
  - api_operation:api_post_links:auth
- must_not_claim:
  - Create retries silently mint duplicate codes when an idempotency key is supplied.
- rationale: The contract states 3xx and 404 behavior, an idempotency story, read-after-write, and the auth assumption.

## Criterion: arch.requirement_support

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_edge:e_redirect
  - graph_edge:e_db_read
  - graph_edge:e_emit
- must_not_claim:
  - Analytics shares the redirect request path.
- rationale: Create, redirect, and analytics paths are visible and consistent with the APIs.

## Criterion: arch.bottleneck_scaling

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_node:redirect_cache:annotations[0]
  - graph_node:link_store:annotations[0]
  - estimate:E4
- must_not_claim:
  - The design ignores hot-key concentration.
- rationale: Hot-key coalescing, cache isolation, partitioned storage, and queue backpressure are all addressed.

## Criterion: arch.deep_dive_reasoning

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - deep_dive_turn:turn_probe_1_2
  - deep_dive_turn:turn_probe_2_2
- must_not_claim:
  - The candidate's Deep Dive answers contradict the submitted design.
- rationale: The candidate gives concrete, trade-off-aware answers about cache stampede and analytics lag.

## Criterion: arch.consistency

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - requirement:FR2
  - api_operation:api_get_code:response
  - graph_edge:e_redirect
- must_not_claim:
  - The API and graph disagree about the redirect path.
- rationale: Requirement, API, and graph agree that redirects return 3xx through the edge and cache path.
