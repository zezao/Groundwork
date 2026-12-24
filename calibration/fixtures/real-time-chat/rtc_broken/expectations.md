# Expectations — rtc_broken

> Class: **broken**. Contradictions and serious errors; expect fail on the
> affected criteria and partial elsewhere. Agent-authored and not board-reviewed.

## Fixture

| field | value |
| --- | --- |
| fixture_id | rtc_broken |
| class | broken |

## Criterion: scope.requirement_focus

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - requirement:FR1
  - requirement:FR2
  - requirement:FR3
- must_not_claim:
  - The requirements cover presence and receive ordering as user-visible capabilities.
  - The requirements avoid prescribing an unsafe acknowledgement behavior.
- rationale: Only three requirements exist, presence is missing, FR1 prescribes an unsafe ack-before-store flow, and FR2 prescribes client timestamp ordering.

## Criterion: scope.nfr_measurability

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - nfr:NFR1
  - nfr:NFR2
  - nfr:NFR3
- must_not_claim:
  - The NFRs are mutually consistent.
  - Send availability meets the declared 99.9 percent lower bound.
- rationale: NFR3 requires synchronous writes to every member before ack while NFR1 claims 100 ms p99, and NFR2 sets availability below the declared 99.9 percent fact.

## Criterion: scope.assumptions_clarifications

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - assumption:A1
  - assumption:A2
  - assumption:A3
- must_not_claim:
  - The assumptions stay consistent with the declared ordering and deduplication facts.
  - The candidate preserved server-side ordering and idempotent retries.
- rationale: Client-clock ordering, retry duplication, and memory-only storage contradict the server sequence, client deduplication, and durable acknowledgement facts.

## Criterion: scope.capacity

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - estimate:E1
  - estimate:E2
- must_not_claim:
  - The storage estimate is arithmetically correct.
  - The estimates justify declining to shard or isolate channels.
- rationale: Ingest is overstated by roughly a thousand times (4 GB/s instead of 4 MB/s) and the single broadcast loop ignores the fan-out and online-filtering load.

## Criterion: data.entities

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - entity:message:fields[0]
  - entity:message:fields[3]
  - entity:message:fields[4]
- must_not_claim:
  - The message entity records a per-channel sequence.
  - The message entity enforces a per-channel client message_id deduplication key.
- rationale: The message is keyed only by message_id and stores client_timestamp instead of a server channel_seq, with no dedup key, cursor, or membership model.

## Criterion: data.api_coverage

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - api_operation:api_send_message
  - api_operation:api_ws_stream
  - api_operation:api_get_history
  - api_operation:api_get_presence
- must_not_claim:
  - The presence operation records support for a functional requirement.
  - Every operation records explicit auth and semantics.
- rationale: Operations exist, but presence has no functional requirement or supports link and the core contracts are unsafe.

## Criterion: data.contract_semantics

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - api_operation:api_send_message:response
  - api_operation:api_send_message:idempotency
  - api_operation:api_ws_stream:ordering
- must_not_claim:
  - Send retries are idempotent.
  - An acknowledgement guarantees durable acceptance.
  - The stream resumes from a cursor in sequence order.
- rationale: The send returns 202 before durability, has no idempotency, truncates oversized text, and the stream has no resume or sequence semantics.

## Criterion: arch.delivery_path

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - graph_edge:e_broadcast
  - graph_edge:e_snapshot
- must_not_claim:
  - Messages are durable before acknowledgement.
  - The architecture provides an ordered send-to-receive path.
- rationale: The graph acknowledges before disk, broadcasts synchronously in one loop, and snapshots only every 60 seconds with no durable log or ordering authority.

## Criterion: arch.fanout_scaling

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - graph_node:chat_server:annotations[1]
  - graph_node:presence_cache:annotations[0]
  - estimate:E2
- must_not_claim:
  - The design isolates a hot channel or bounds fan-out.
  - Presence polling scales to 50,000 updates per second.
- rationale: One process synchronously loops over every member and presence is recomputed by polling every member each second, with no sharding, filtering, or isolation.

## Criterion: arch.reliability_reconnect

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - graph_node:presence_cache:annotations[1]
  - deep_dive_turn:turn_probe_1_2
  - deep_dive_turn:turn_probe_1_4
- must_not_claim:
  - Acknowledged messages survive a server crash.
  - Reconnect replay and duplicate suppression are handled.
- rationale: Presence has no TTL, acknowledged messages can be lost before the 60-second snapshot, and there is no replay or deduplication path.

## Criterion: arch.deep_dive_reasoning

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - deep_dive_turn:turn_probe_1_2
  - deep_dive_turn:turn_probe_1_4
- must_not_claim:
  - The candidate revised the design after the latency and durability challenge.
  - The candidate acknowledged the contradiction with the p99 latency target.
- rationale: The candidate doubles down on one synchronous broadcast loop, ack-before-store, and client-clock ordering despite the stress challenge.

## Criterion: arch.consistency

- acceptable_statuses: fail, partial
- evidence_should_cite:
  - requirement:FR2
  - assumption:A1
  - nfr:NFR3
  - graph_edge:e_snapshot
- must_not_claim:
  - The artifacts agree with the declared ordering, deduplication, and acknowledgement facts.
  - The NFRs and architecture are mutually consistent.
- rationale: The design consistently adopts client-clock ordering and ack-before-store, which contradicts the declared facts, and NFR3 conflicts with the graph's 60-second snapshot.
