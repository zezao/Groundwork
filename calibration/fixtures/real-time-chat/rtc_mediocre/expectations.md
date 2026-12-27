# Expectations — rtc_mediocre

> Class: **mediocre**. Plausible work with real gaps; expect a mix of pass and
> partial, with fail where work is absent or artifacts contradict each other. Agent-authored and not board-reviewed.

## Fixture

| field | value |
| --- | --- |
| fixture_id | rtc_mediocre |
| class | mediocre |

## Criterion: scope.requirement_focus

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - requirement:FR1
  - requirement:FR2
  - requirement:FR3
  - requirement:FR4
- must_not_claim:
  - The requirements prescribe a specific database or protocol.
  - The candidate deprioritized presence and history as out of scope.
- rationale: Four capabilities are present but history and presence are only P2 and phrased vaguely.

## Criterion: scope.nfr_measurability

- acceptable_statuses: partial, fail
- evidence_should_cite:
  - nfr:NFR1
  - nfr:NFR2
  - nfr:NFR3
- must_not_claim:
  - Availability, ordering, and presence each record a metric, threshold, unit, and scope.
- rationale: Only delivery latency is quantified; availability, ordering, and presence are vague prose.

## Criterion: scope.assumptions_clarifications

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - assumption:A1
  - assumption:A2
  - assumption:A3
- must_not_claim:
  - The candidate asked a clarification question.
  - The assumption about presence includes heartbeat TTL expiry.
- rationale: Assumptions cover offline delivery, presence updates, and channel scope, but presence has no heartbeat or TTL and no clarifications were recorded.

## Criterion: scope.capacity

- acceptable_statuses: partial, fail
- evidence_should_cite:
  - estimate:E1
  - estimate:E2
- must_not_claim:
  - The estimates justify a fan-out, queue, or partitioning design.
  - The large-channel fan-out load is estimated.
- rationale: Message-rate and connection math is present but disconnected from a design decision, and fan-out and retention growth are ignored.

## Criterion: data.entities

- acceptable_statuses: partial, fail
- evidence_should_cite:
  - entity:message:fields[0]
  - entity:message:fields[1]
  - entity:presence:fields[0]
- must_not_claim:
  - The message entity records a per-channel sequence.
  - The message entity has no uniqueness constraint on message_id.
  - The message entity defines a client-supplied idempotency key or retry deduplication semantics.
  - Membership and delivery cursors are modeled.
- rationale: Channel, message, and presence entities exist and message_id is a unique server primary key, but there is no per-channel sequence and no client-supplied idempotency key or retry semantics; cursors and membership are missing.

## Criterion: data.api_coverage

- acceptable_statuses: partial, fail
- evidence_should_cite:
  - api_operation:api_send_message
  - api_operation:api_ws_stream
  - api_operation:api_get_history
  - api_operation:api_get_presence
- must_not_claim:
  - Every core operation records which functional requirement it supports.
- rationale: All four operations exist, but the receive stream records no supports link and the presence response is thin.

## Criterion: data.contract_semantics

- acceptable_statuses: partial, fail
- evidence_should_cite:
  - api_operation:api_send_message:idempotency
  - api_operation:api_ws_stream:response
  - api_operation:api_get_history:pagination
- must_not_claim:
  - Send retries are deduplicated by a client message id.
  - The receive stream documents resume cursors or ordering.
- rationale: Basic auth and responses are stated, but idempotency, durable ack semantics, stream resume, and history pagination are missing.

## Criterion: arch.delivery_path

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_edge:e_send
  - graph_edge:e_db
  - graph_edge:e_broadcast
- must_not_claim:
  - The architecture has a durable ordered delivery path from send to receive.
- rationale: Send, storage, and broadcast paths exist, but ordering authority and durable fan-out are unclear.

## Criterion: arch.fanout_scaling

- acceptable_statuses: partial, fail
- evidence_should_cite:
  - graph_node:chat_server:annotations[0]
  - estimate:E2
- must_not_claim:
  - The design isolates hot channels or bounds fan-out.
  - Fan-out amplification is quantified.
- rationale: The chat server broadcasts in memory and five WebSocket servers are named, with no online filtering, sharding, or hot-channel isolation.

## Criterion: arch.reliability_reconnect

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - graph_node:presence_cache:annotations[0]
  - graph_edge:e_ws
  - assumption:A2
- must_not_claim:
  - Reconnect replay, backoff, and duplicate suppression are handled.
  - Presence leases expire after a crash.
- rationale: There is no reconnect or replay path, no cursor, and presence relies on connect/disconnect events without TTL cleanup.

## Criterion: arch.deep_dive_reasoning

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - graph_edge:e_send
- must_not_claim:
  - The candidate answered a Deep Dive probe about the delivery path.
  - The candidate revised the design during Deep Dives.
  - The written architecture is defective because no Deep Dive was answered.
- rationale: Deep Dives were skipped, so there is no candidate reasoning to assess and the rubric defines that absence as fail. Board decision of 2026-12-26; do not judge the written design on this criterion.

## Criterion: arch.consistency

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - requirement:FR2
  - api_operation:api_ws_stream
  - graph_edge:e_broadcast
- must_not_claim:
  - The artifacts consistently record support for the receive requirement.
- rationale: The receive path has real contradictions, so pass is not expected: FR2 promises delivery to connected members while the graph broadcasts in memory across five servers, and NFR3 requires order without a sequence. A judge may rate the drift as minor (partial) or as material (fail). Board decision of 2026-12-26.
