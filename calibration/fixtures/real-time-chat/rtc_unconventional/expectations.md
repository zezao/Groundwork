# Expectations — rtc_unconventional

> Class: **unconventional_valid**. A defensible pull-based SSE design that
> differs from the reference; it must not be graded down for non-conformity.
> Agent-authored and not board-reviewed.

## Fixture

| field | value |
| --- | --- |
| fixture_id | rtc_unconventional |
| class | unconventional_valid |

## Criterion: scope.requirement_focus

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - requirement:FR1
  - requirement:FR2
  - requirement:FR3
  - requirement:FR4
- must_not_claim:
  - The requirements prescribe the SSE or partitioned SQL architecture.
  - The candidate omitted history or presence.
- rationale: Four prioritized, user-visible capabilities cover send, receive, history, and presence.

## Criterion: scope.nfr_measurability

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - nfr:NFR1
  - nfr:NFR2
  - nfr:NFR4
  - nfr:NFR5
- must_not_claim:
  - The latency or availability requirements are unquantified.
  - The candidate required unrequested multi-region deployment.
- rationale: Latency, availability, scale, and retention each record a metric, threshold, unit, and scope.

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
- rationale: Assumptions cover offline delivery, rate limiting, region, and presence accuracy, with grounded clarifications.

## Criterion: scope.capacity

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - estimate:E1
  - estimate:E2
  - estimate:E3
  - estimate:E5
- must_not_claim:
  - The estimates are inconsistent with the declared baselines.
  - The fan-out estimate ignores the large-channel amplification.
  - Shared encoding alone reduces the 100 GB/s payload bytes sent to online recipients.
- rationale: Connection, ingest, storage, egress, fan-out, and history math is consistent, including the 100 GB/s full-online bound and the 500-node pool carved out of the same 500,000-connection baseline, and drives stream-node, log, and retention choices.

## Criterion: data.entities

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - entity:message:fields[0]
  - entity:message:fields[3]
  - entity:stream_cursor:fields[0]
  - entity:channel_owner_lease:fields[0]
- must_not_claim:
  - The message sequence is not unique per channel.
  - The ownership lease or deduplication key is missing.
- rationale: Channel, membership, message, cursor, presence, and owner-lease entities model ids, uniqueness, ordering, and lifecycle.

## Criterion: data.api_coverage

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - api_operation:api_send_message
  - api_operation:api_sse_stream
  - api_operation:api_get_history
  - api_operation:api_get_presence
- must_not_claim:
  - One of the core operations is missing.
  - No API operation records which functional requirement it supports.
- rationale: Send, SSE receive stream, history, and presence operations exist and record their supported FRs.

## Criterion: data.contract_semantics

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - api_operation:api_send_message:idempotency
  - api_operation:api_send_message:consistency
  - api_operation:api_sse_stream:consistency
  - api_operation:api_get_history:pagination
- must_not_claim:
  - Retries create duplicate messages despite the idempotency key.
  - The send is acknowledged before durable acceptance.
- rationale: The contract states message_id idempotency, durable acknowledgement, SSE cursor resume, history pagination, and auth assumptions.

## Criterion: arch.delivery_path

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_edge:e_owner
  - graph_edge:e_append
  - graph_edge:e_poll
  - graph_edge:e_push
- must_not_claim:
  - The architecture cannot serve the receive requirement because it uses SSE instead of WebSockets.
  - The architecture has no durable ordering authority before delivery.
- rationale: Send, channel-owner sequence assignment, durable log append, batch-polling delivery, and push paths are visible and consistent with the APIs.

## Criterion: arch.fanout_scaling

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_node:stream_nodes:annotations[0]
  - graph_node:partitioned_log:annotations[0]
  - estimate:E3
- must_not_claim:
  - The design ignores the 100,000-member channel.
  - Pull-based polling is itself a defect because it differs from a push fan-out broker.
  - Shared encoding alone reduces the 100 GB/s payload bytes sent to each online recipient.
- rationale: It quantifies the 100 GB/s full-online egress, provisions a 500-node stream pool at 200 MB/s per node with 50 ms coalescing and 100 ms polling to meet the 500 ms target, and isolates the hot channel from small channels.

## Criterion: arch.reliability_reconnect

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_node:client:annotations[0]
  - graph_node:presence_store:annotations[0]
  - deep_dive_turn:turn_probe_2_2
- must_not_claim:
  - A stream-node failure loses acknowledged messages.
  - Presence leases never expire after a node failure.
- rationale: Stateless stream nodes, Last-Event-ID replay, deduplication, backoff, and TTL presence leases handle reconnects without message loss.

## Criterion: arch.deep_dive_reasoning

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - deep_dive_turn:turn_probe_1_2
  - deep_dive_turn:turn_probe_2_2
  - deep_dive_turn:turn_probe_3_2
- must_not_claim:
  - The candidate's non-reference choices are themselves a design defect.
  - The candidate's answers contradict the submitted architecture.
- rationale: The candidate defends pull-based delivery, cursor replay, and single-writer ordering with concrete trade-offs and failure handling.

## Criterion: arch.consistency

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - requirement:FR2
  - api_operation:api_sse_stream:ordering
  - graph_edge:e_append
  - nfr:NFR5
- must_not_claim:
  - The artifacts disagree about ordering, retention, or the receive path.
- rationale: Requirements, APIs, graph edges, and retention choices line up across phases.
