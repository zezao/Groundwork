# Expectations — us_broken

> Class: **broken**. Contradictions and serious errors; expect fail on the affected
> criteria and partial elsewhere.

## Fixture

| field | value |
| --- | --- |
| fixture_id | us_broken |
| class | broken |

## Criterion: scope.requirement_focus

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - requirement:FR1
  - requirement:FR2
- must_not_claim:
  - The stats requirement is a prioritized functional requirement.
- rationale: Only create and redirect are recorded, and the redirect is phrased as a fetch rather than a redirect.

## Criterion: scope.nfr_measurability

- acceptable_statuses: partial, pass
- evidence_should_cite:
  - nfr:NFR1
  - nfr:NFR3
- must_not_claim:
  - The NFRs are mutually consistent.
- rationale: All three NFRs record a metric, threshold, unit, and scope, so this criterion should pass; fail is not defensible here. The contradiction between NFR3 and NFR1 is penalized under arch.consistency. Board decision of 2026-12-26.

## Criterion: scope.assumptions_clarifications

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - assumption:A1
  - assumption:A4
- must_not_claim:
  - The assumptions stay consistent with the declared problem facts.
- rationale: Assuming codes need not be unique contradicts the uniqueness the product requires, and discarding caching contradicts the latency target.

## Criterion: scope.capacity

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - estimate:E1
  - estimate:E2
- must_not_claim:
  - The storage estimate is arithmetically correct.
- rationale: The storage estimate is off by orders of magnitude and the capacity work is used to justify a design that cannot meet the NFRs.

## Criterion: data.entities

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - entity:link:fields[0]
  - entity:link:fields[1]
- must_not_claim:
  - The link code is a unique primary key.
- rationale: The link is keyed by long_url and the code is not unique, so two URLs can share a code and redirect incorrectly.

## Criterion: data.api_coverage

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - api_operation:api_post_links
  - api_operation:api_get_code
  - api_operation:api_get_links_code_stats
- must_not_claim:
  - The API records a stats operation as supporting a functional requirement.
- rationale: A stats operation exists but no stats requirement or supports link is recorded.

## Criterion: data.contract_semantics

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - api_operation:api_get_code:response
  - api_operation:api_post_links:idempotency
  - api_operation:api_get_links_code_stats:auth
- must_not_claim:
  - The redirect operation returns a 3xx response as the declared fact requires.
- rationale: The redirect returns 200 JSON, retries mint new codes, and stats has no authorization story.

## Criterion: arch.requirement_support

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - graph_edge:e_lookup
  - graph_edge:e_click
- must_not_claim:
  - Analytics is isolated from the redirect critical path.
- rationale: The graph writes a click synchronously on the redirect and has no cache, so it cannot serve the stated redirect requirement.

## Criterion: arch.bottleneck_scaling

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - graph_node:link_store:subtitle
  - graph_node:click_store:subtitle
- must_not_claim:
  - The design addresses hot-key concentration.
- rationale: The design relies on one primary with synchronous click writes and rejects a cache.

## Criterion: arch.deep_dive_reasoning

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - deep_dive_turn:turn_probe_1_2
- must_not_claim:
  - The candidate revised the design after the latency challenge.
- rationale: The candidate doubles down on synchronous analytics and no cache, contradicting the stated NFRs.

## Criterion: arch.consistency

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - requirement:FR2
  - api_operation:api_get_code:response
  - assumption:A1
- must_not_claim:
  - The artifacts agree about redirect and uniqueness semantics.
- rationale: The requirement says redirect, the API returns JSON, and the assumption removes code uniqueness.
