# Expectations — rtc_strong

> Class: **strong**. Strong work may still have minor gaps; not every criterion
> must be pass. Agent-authored and not board-reviewed.

## Fixture

| field | value |
| --- | --- |
| fixture_id | rtc_strong |
| class | strong |

## Criterion: scope.requirement_focus

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - requirement:FR1
  - requirement:FR2
  - requirement:FR3
  - requirement:FR4
- must_not_claim:
  - The requirements prescribe a specific database, broker, or gateway technology.
  - The candidate omitted history or presence.
- rationale: Four prioritized user-visible capabilities cover send, receive, history, and presence.

## Criterion: scope.nfr_measurability

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - nfr:NFR1
  - nfr:NFR2
  - nfr:NFR4
  - nfr:NFR5
- must_not_claim:
  - The latency or availability requirements are unquantified.
  - The candidate required unrequested multi-region residency.
- rationale: Delivery latency, availability, connection scale, and retention each record a metric, threshold, unit, and scope.

## Criterion: scope.assumptions_clarifications

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - assumption:A1
  - assumption:A2
  - assumption:A4
  - assumption:A5
- must_not_claim:
  - The candidate treated an unspecified area as a fixed problem fact.
  - The candidate added push notifications as a stated requirement.
- rationale: Assumptions cover offline delivery, rate limiting, region, and presence accuracy, and grounded clarifications cite declared facts.

## Criterion: scope.capacity

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - estimate:E1
  - estimate:E2
  - estimate:E3
  - estimate:E5
- must_not_claim:
  - The fan-out estimate ignores the large-channel amplification.
  - The storage estimate is disconnected from retention.
- rationale: Connection, ingest, storage, fan-out, and history math is consistent and drives gateway, log, and retention choices.

## Criterion: data.entities

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - entity:message:fields[0]
  - entity:message:fields[3]
  - entity:delivery_cursor:fields[0]
  - entity:presence_lease:fields[0]
- must_not_claim:
  - The message sequence is not unique per channel.
  - The entity model has no deduplication key for retried sends.
- rationale: Channel, membership, message, cursor, and presence entities model ids, uniqueness, ordering, and lifecycle.

## Criterion: data.api_coverage

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - api_operation:api_send_message
  - api_operation:api_ws_stream
  - api_operation:api_get_history
  - api_operation:api_get_presence
- must_not_claim:
  - A core operation is missing.
  - No API operation records which functional requirement it supports.
- rationale: Send, receive stream, history, and presence operations exist and record their supported FRs.

## Criterion: data.contract_semantics

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - api_operation:api_send_message:idempotency
  - api_operation:api_send_message:consistency
  - api_operation:api_ws_stream:ordering
  - api_operation:api_get_history:pagination
- must_not_claim:
  - Retries create duplicate messages despite the idempotency key.
  - The send is acknowledged before durable acceptance.
- rationale: The contract states message_id idempotency, durable ack semantics, stream resume ordering, pagination, and auth assumptions.

## Criterion: arch.delivery_path

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_edge:e_append
  - graph_edge:e_consume
  - graph_edge:e_push
  - graph_edge:e_history_read
- must_not_claim:
  - The architecture delivers messages directly from the API handler without a durable path.
  - The live stream and history paths use unrelated ordering.
- rationale: Send, durable append, fan-out, live delivery, and history paths are visible and consistent with the APIs.

## Criterion: arch.fanout_scaling

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_node:fanout_workers:annotations[0]
  - graph_node:message_log:annotations[0]
  - estimate:E3
- must_not_claim:
  - The design ignores fan-out amplification for a 100,000-member channel.
  - One publish per member per message is presented as sufficient.
- rationale: Online filtering, sharded per-channel workers, bounded queues, and isolation address large and hot channels.

## Criterion: arch.reliability_reconnect

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_node:ws_gateway:annotations[0]
  - graph_node:presence_store:annotations[0]
  - deep_dive_turn:turn_probe_2_2
- must_not_claim:
  - Gateway failure loses acknowledged messages.
  - Presence leases never expire after a crash.
- rationale: Gateway failover, cursor replay, message_id deduplication, reconnect backoff, and bounded presence cleanup are handled.

## Criterion: arch.deep_dive_reasoning

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - deep_dive_turn:turn_probe_1_2
  - deep_dive_turn:turn_probe_2_2
  - deep_dive_turn:turn_probe_3_2
- must_not_claim:
  - The candidate answered Deep Dives with only generic definitions.
  - The candidate's answers contradict the submitted architecture.
- rationale: The candidate gives concrete, trade-off-aware answers about fan-out, reconnect storms, and idempotent ordering.

## Criterion: arch.consistency

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - requirement:FR2
  - api_operation:api_ws_stream:ordering
  - graph_edge:e_consume
  - nfr:NFR5
- must_not_claim:
  - The API, graph, and NFRs disagree about ordering, retention, or presence.
- rationale: Requirements, APIs, graph edges, and retention choices line up across phases.
