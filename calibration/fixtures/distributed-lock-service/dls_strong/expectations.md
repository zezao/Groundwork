# Expectations — dls_strong

> Class: **strong**. Strong work may still have minor gaps; not every criterion
> must be pass. Agent-authored and not board-reviewed.

## Fixture

| field | value |
| --- | --- |
| fixture_id | dls_strong |
| class | strong |

## Criterion: scope.requirement_focus

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - requirement:FR1
  - requirement:FR2
  - requirement:FR3
  - requirement:FR4
- must_not_claim:
  - The requirements prescribe a specific database, consensus implementation, or clock service.
  - Renewal, expiry, or exclusivity is absent from the requirements.
- rationale: Four prioritized capabilities cover acquire, renew/release/expiry, fencing at the protected resource, and safe retries.

## Criterion: scope.nfr_measurability

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - nfr:NFR1
  - nfr:NFR2
  - nfr:NFR3
  - nfr:NFR4
  - nfr:NFR5
- must_not_claim:
  - The latency or availability target is unquantified.
  - Safety is treated as subordinate to availability during partitions.
- rationale: Acquire latency, availability, safety precedence, capacity, and acknowledged-grant durability are stated with targets and scope.

## Criterion: scope.assumptions_clarifications

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - assumption:A1
  - assumption:A2
  - assumption:A3
  - assumption:A4
- must_not_claim:
  - The candidate treated an unspecified area as a declared fact.
  - The candidate assumed perfectly synchronized clocks or multi-region service.
- rationale: Waiting, clock behavior, multi-region scope, and out-of-scope administrative features are explicit and consistent with the facts.

## Criterion: scope.capacity

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - estimate:E1
  - estimate:E2
  - estimate:E3
  - estimate:E4
- must_not_claim:
  - The state estimate is wrong by an order of magnitude.
  - The renewal load is ignored or arithmetically inconsistent.
- rationale: Lock-state size, renewal-dominated write load, and hot-lock contention are computed correctly and tied to batching, partitioning, and backoff choices.

## Criterion: data.entities

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - entity:lock:fields[0]
  - entity:lock:fields[4]
  - entity:lock:lifecycle_notes
  - entity:fencing_record:fields[2]
- must_not_claim:
  - The lock entity lacks a unique name key or fencing token.
  - The fencing state is not keyed per resource and lock name.
- rationale: The lock entity keys by lock name and records owner, grant, lease, and increasing token; the fencing record stores the highest accepted token per resource and lock name.

## Criterion: data.api_coverage

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - api_operation:api_acquire_lock
  - api_operation:api_renew_lock
  - api_operation:api_release_lock
  - api_operation:api_protected_write
- must_not_claim:
  - Acquire, renew, or release is missing.
  - No operation records supports_requirement_ids or a functional requirement is unsupported.
- rationale: Acquire, renew, release, and protected-write operations exist and link back to the functional requirements.

## Criterion: data.contract_semantics

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - api_operation:api_acquire_lock:response
  - api_operation:api_acquire_lock:idempotency
  - api_operation:api_renew_lock:error_semantics
  - api_operation:api_release_lock:error_semantics
- must_not_claim:
  - A retry is explicitly able to create a second grant for the same request.
  - Renew or release can succeed for a non-owner or expired grant.
- rationale: The contracts define grant identity, lease, token, ownership-proof outcomes, distinct held/expired/unavailable results, and safe request-id retries.

## Criterion: arch.requirement_support

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_edge:e_acquire
  - graph_edge:e_coordinate
  - graph_edge:e_commit
  - graph_edge:e_fence
- must_not_claim:
  - Lock lifecycle calls bypass the single authority.
  - The protected resource and fencing enforcement are absent from the architecture.
- rationale: Acquire, renew, and release paths reach one replicated authority, the lock store is shown, and the protected resource plus token registration path are visible.

## Criterion: arch.safety_fencing

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_edge:e_fence:annotations[0]
  - graph_node:protected_storage:annotations[0]
  - entity:fencing_record:lifecycle_notes
  - deep_dive_turn:turn_probe_1_2
- must_not_claim:
  - The client's own clock is presented as the fencing enforcement.
  - The resource accepts writes with an older token after a new grant is effective.
- rationale: The new grant's token is registered at the protected resource before acknowledgement, the resource stores the highest accepted token per lock name, and stale writes are rejected atomically.

## Criterion: arch.failover_availability

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_node:lock_coordinator:annotations[0]
  - graph_node:lock_store:annotations[0]
  - graph_edge:e_commit:annotations[0]
  - deep_dive_turn:turn_probe_2_2
- must_not_claim:
  - Asynchronous replica promotion is presented as safe for acknowledged grants.
  - The design fails open or grants locally without quorum.
- rationale: Majority commit preserves acknowledged grants, a deposed leader cannot grant, quorum loss refuses requests, and the availability trade-off is stated.

## Criterion: arch.bottleneck_scaling

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - estimate:E2
  - estimate:E4
  - graph_node:lock_coordinator:annotations[1]
  - deep_dive_turn:turn_probe_3_2
- must_not_claim:
  - One hot lock name is claimed to be splittable by partitioning.
  - Renewal write load is ignored.
- rationale: Renewal-dominated aggregate load is reduced with partitioning and session batching, while one hot name is shaped with jittered retries or waiter notification and cannot be split.

## Criterion: arch.deep_dive_reasoning

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - deep_dive_turn:turn_probe_1_2
  - deep_dive_turn:turn_probe_2_2
  - deep_dive_turn:turn_probe_3_2
- must_not_claim:
  - The candidate gives only generic textbook answers without tracing failure sequences.
  - The answers contradict the submitted design.
- rationale: The candidate traces paused-holder fencing, leader failure and quorum loss, and hot-lock renewal load concretely and consistently with the architecture.

## Criterion: arch.consistency

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - requirement:FR2
  - api_operation:api_acquire_lock:consistency
  - graph_edge:e_commit
  - nfr:NFR5
- must_not_claim:
  - The artifacts disagree about ownership, expiry, fencing, or failover.
- rationale: Requirements, API contracts, graph edges, NFRs, and entity fields all describe the same ownership, expiry, fencing, and failover behavior.
