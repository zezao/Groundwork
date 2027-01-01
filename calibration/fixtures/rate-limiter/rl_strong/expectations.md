# Expectations — rl_strong

> Class: **strong**. Strong work may still have minor gaps; not every criterion
> must be pass. Agent-authored and not board-reviewed.

## Fixture

| field | value |
| --- | --- |
| fixture_id | rl_strong |
| class | strong |

## Criterion: scope.requirement_focus

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - requirement:FR1
  - requirement:FR2
  - requirement:FR3
- must_not_claim:
  - The requirements prescribe a specific counter store or rule database.
  - Rejection behavior or plan-limit management is absent.
- rationale: Three prioritized capabilities cover per-key admission, rejecting excess requests with retry information, and authorized limit changes.

## Criterion: scope.nfr_measurability

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - nfr:NFR1
  - nfr:NFR2
  - nfr:NFR3
  - nfr:NFR4
  - nfr:NFR5
- must_not_claim:
  - Added latency or availability is unquantified.
  - The candidate treats looser enforcement during an outage as normal-operation accuracy.
- rationale: Added latency, availability, normal over-admission, scale, and limit propagation are quantified with units and scope, and outage behavior is stated.

## Criterion: scope.assumptions_clarifications

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - assumption:A1
  - assumption:A2
  - assumption:A3
  - assumption:A4
- must_not_claim:
  - The candidate treated an unspecified window or multi-region behavior as a declared fact.
  - The candidate made accepted-response headers or anonymous limits a requirement.
- rationale: The assumptions state counting-window, region, out-of-scope dimensions, and outage positions consistently with the declared facts.

## Criterion: scope.capacity

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - estimate:E1
  - estimate:E2
  - estimate:E3
  - estimate:E4
- must_not_claim:
  - The counter memory or throughput estimate is off by an order of magnitude.
  - The hot-key concentration is ignored or assumed solvable by partitioning.
- rationale: Decision throughput, counter memory, latency-budget round trips, and hot-key concentration are computed correctly and tied to concrete design choices.

## Criterion: data.entities

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - entity:plan:fields[0]
  - entity:plan:fields[1]
  - entity:api_key:fields[1]
  - entity:rate_counter:lifecycle_notes
- must_not_claim:
  - The rule entity lacks a plan key, sustained rate, or burst capacity.
  - The counter entity lacks a per-key key or lifetime.
- rationale: Plan rules, API-key-to-plan mapping, and per-key token-bucket state are modelled with keys, required fields, and expiry/reconciliation lifecycle.

## Criterion: data.api_coverage

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - api_operation:api_check_request
  - api_operation:api_update_plan
- must_not_claim:
  - No decision or rejection contract exists.
  - Limit management has no operation or no support links are recorded.
- rationale: The request check/rejection contract and authorized plan update operation both exist and record their supported functional requirements.

## Criterion: data.contract_semantics

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - api_operation:api_check_request:response
  - api_operation:api_check_request:error_semantics
  - api_operation:api_check_request:consistency
  - api_operation:api_update_plan:auth
- must_not_claim:
  - The API rejects all requests when the limiter timeout occurs.
  - Plan changes are unauthenticated or available to API clients.
- rationale: Contracts distinguish allowed and 429 outcomes, return retry timing, define timeout fallback, and restrict management to authorized operators.

## Criterion: arch.requirement_support

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_edge:e_request
  - graph_edge:e_admit
  - graph_edge:e_consume
  - graph_edge:e_rule_read
  - graph_edge:e_rule_push
- must_not_claim:
  - Requests reach the protected API without passing the check.
  - Limit changes have no path to the limiter or the check cannot reach counters.
- rationale: The request crosses the limiter before the protected API, the check reaches atomic counter state, and plan changes propagate to the limiter.

## Criterion: arch.enforcement_accuracy

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_node:counter_store:annotations[1]
  - entity:rate_counter:lifecycle_notes
  - api_operation:api_check_request:consistency
  - deep_dive_turn:turn_probe_1_2
- must_not_claim:
  - A non-atomic read-then-write is presented as exact enforcement.
  - Independent full limits are granted to copies of one key.
- rationale: Per-key refill and consume are atomic in one shared authority, with a stated over-admission bound and explicit rejection of unbounded local leases.

## Criterion: arch.failure_behavior

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_node:rate_limiter:annotations[2]
  - assumption:A5
  - api_operation:api_check_request:error_semantics
  - deep_dive_turn:turn_probe_2_2
- must_not_claim:
  - A limiter outage blocks the protected API.
  - Fallback behavior hides the protection loss or pretends normal accuracy still holds.
- rationale: A short timeout and circuit breaker use a conservative local fallback, keep the API available, and acknowledge looser enforcement until recovery.

## Criterion: arch.bottleneck_scaling

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - estimate:E1
  - estimate:E4
  - graph_node:counter_store:annotations[1]
  - deep_dive_turn:turn_probe_3_2
- must_not_claim:
  - Partitioning is claimed to split one hot API key.
  - Aggregate decision throughput is ignored.
- rationale: Aggregate load is partitioned by API key, while the single hot key is isolated with cheap local rejection or bounded leases and expiry of idle counters.

## Criterion: arch.deep_dive_reasoning

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - deep_dive_turn:turn_probe_1_2
  - deep_dive_turn:turn_probe_2_2
  - deep_dive_turn:turn_probe_3_2
- must_not_claim:
  - The candidate gives only generic definitions without tracing a scenario.
  - The answers contradict the submitted design.
- rationale: The candidate traces atomic contention, slow-store fallback, and hot-key concentration concretely and consistently with the architecture.

## Criterion: arch.consistency

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - requirement:FR3
  - api_operation:api_update_plan:consistency
  - graph_edge:e_rule_push
  - nfr:NFR5
- must_not_claim:
  - Requirements, API, graph, and NFRs disagree about admission, rejection, propagation, or failure behavior.
- rationale: Requirements, contract semantics, graph propagation edges, and NFRs agree on atomic enforcement, 429 behavior, 60-second propagation, and fallback degradation.
