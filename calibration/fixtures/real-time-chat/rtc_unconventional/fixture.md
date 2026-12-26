# Calibration fixture — rtc_unconventional

> Class: **unconventional_valid**. A defensible pull-based design that differs
> from the reference: SSE stream nodes batch-poll a partitioned SQL message log
> managed by single-writer channel owner shards, instead of WebSocket gateways
> plus a Kafka fan-out worker tier. Agent-authored and not board-reviewed.

## Problem prompt

Design a real-time chat service where users can join channels and exchange messages instantly across devices. Users should be able to see recent message history and presence status.

## Phase 1 — Problem & scoping

### Functional requirements

| ID | Priority | Requirement |
| --- | --- | --- |
| FR1 | P0 | A channel member can send a UTF-8 text message and receive an acknowledgement with its channel sequence after durable acceptance. |
| FR2 | P0 | Online channel members receive new messages in order in near real time. |
| FR3 | P1 | A member joining or reconnecting can load the most recent 100 messages in a channel. |
| FR4 | P1 | Users can see online or offline presence for members of their channels. |

### Non-functional requirements

| ID | Requirement | Metric | Threshold | Unit | Scope |
| --- | --- | --- | --- | --- | --- |
| NFR1 | p99 delivery latency stays at or below 500 ms for online recipients in the same region. | p99 delivery latency | 500 | ms | online same-region recipients |
| NFR2 | Message-send availability is at least 99.9%. | availability | 99.9 | percent | send path |
| NFR3 | Per-channel ordering and at-least-once delivery hold, with clients deduplicating by message_id. | ordering | — | — | delivery path |
| NFR4 | Baseline 500,000 concurrent connections and 20,000 messages/s are supported with reconnect resume from cursors. | concurrent connections | 500000 | connections | whole service |
| NFR5 | Message history is retained for 90 days and serves 5,000 history reads/s. | retention | 90 | days | message store |
| NFR6 | Presence sustains 50,000 updates/s with bounded convergence after reconnects. | presence updates | 50000 | updates/s | presence path |

### Assumptions

| ID | Assumption |
| --- | --- |
| A1 | Offline delivery is out of scope; unread messages remain in the log and replay through the SSE cursor on reconnect. |
| A2 | Rate limiting and abuse controls are unspecified, so per-connection send and connect limits are configurable at the edge. |
| A3 | Only public channels are in scope; group direct messages and other channel types are out of scope. |
| A4 | One region with three availability zones is enough; multi-region is out of scope. |
| A5 | Presence is best-effort online or offline derived from heartbeat TTL, with no last-seen timestamps or typing indicators. |
| A6 | Editing and deleting messages are out of scope. |

### Capacity estimates

| ID | Estimate | Calculation | Implication |
| --- | --- | --- | --- |
| E1 | 500,000 SSE connections at about 15 KB of stream-node state each is about 7.5 GB. | 500000 x 15000 bytes is about 7.5 GB; 500000 / 20000 is 25 stream nodes of connection-state capacity | Connection-state memory alone would fit on 25 nodes, but active egress is the binding constraint: E3 allocates 100,000 of the 500,000 baseline sockets to a dedicated hot-channel pool and the remaining 400,000 to general stream nodes. |
| E2 | Message ingest is about 4 MB/s, about 345 GB/day, and about 31 TB over 90 days. | 20000 messages/s x 200 bytes is 4 MB/s; x 86400 is about 345 GB/day; x 90 is about 31 TB | Hash-partition the SQL log by channel_id so the unique keys include the partition key, keep 90 days of rows, and purge older rows in batches using a created_at index. |
| E3 | A 100,000-member channel at 5,000 messages/s is 500 million deliveries/s; at 200 bytes each that is 100 GB/s of payload egress, which shared encoding reduces CPU for but does not reduce bytes. | 100000 x 5000 = 500000000 deliveries/s; x 200 bytes = 100 GB/s; 500 stream nodes with 200 sockets each hold 100,000 hot-channel sockets, and the remaining 400,000 baseline connections use 20 general nodes at 20,000 each | The 500-node pool is carved from the same 500,000-connection baseline, not added on top of it: 100,000 hot-channel sockets plus 400,000 other connections equal the baseline across 520 nodes when that channel is fully online. Each hot-pool node sends 200 MB/s and 4,000 batched writes/s with 100 ms polls and 50 ms coalescing, so the full-online 100 GB/s egress completes within the 500 ms budget and is isolated from other channels. |
| E4 | Presence at 50,000 updates/s is about 10 MB/s if keyed by connection lease and scoped to channel members. | 50000 x 200 bytes is about 10 MB/s | Use short-TTL connection leases and never broadcast presence globally. |
| E5 | History reads at 5,000 reads/s x 100 messages x 200 bytes is about 100 MB/s. | 5000 x 100 x 200 bytes is about 100 MB/s | Serve history from read replicas of the partitioned log, separate from write owners. |

### Clarifications

| ID | Question | Answer | Supporting fact IDs |
| --- | --- | --- | --- |
| C1 | Are attachments or edits supported? | Messages are UTF-8 text only, at most 4096 characters; attachments, rich media, and message threads are out of scope. Editing and deleting messages are out of scope. | F_TEXT_ONLY; F_EDIT_DELETE |
| C2 | What does presence include? | Presence is shown as online or offline only; last-seen timestamps and typing indicators are out of scope. | F_PRESENCE |
| C3 | How is history retained? | Message history is retained for 90 days. | F_RETENTION |
| C4 | What happens to messages for offline members? | That is not specified by the problem; you may state an assumption and defend it. | |

## Phase 2 — Core entities & API

### Entities

**channel**
- id: channel
- purpose: A public chat channel.
- channel_id (uuid, primary key, unique)
- name (string, not null)
- created_at (timestamp, not null)
- key: (channel_id)

**membership**
- id: membership
- purpose: Authorizes channel reads, sends, and presence visibility.
- channel_id (uuid, foreign key, not null)
- user_id (uuid, foreign key, not null)
- joined_at (timestamp, not null)
- key: (channel_id, user_id)
- relationship: channel, many-to-one, each membership belongs to one channel
- relationship: user, many-to-one, each membership belongs to one user

**user**
- id: user
- purpose: A signed-in user from the existing identity service.
- user_id (uuid, primary key, unique)
- display_name (string, not null)
- key: (user_id)
- lifecycle: Owned by the existing identity service; account creation is out of scope.

**message**
- id: message
- purpose: One immutable channel message stored in the partitioned log.
- message_id (uuid, not null)
- channel_id (uuid, foreign key, not null)
- sender_id (uuid, foreign key, not null)
- channel_seq (bigint, not null)
- text (string, not null)
- created_at (timestamp, not null)
- key: (channel_id, message_id)
- key: (channel_id, channel_seq)
- relationship: channel, many-to-one, each message belongs to one channel
- relationship: user, many-to-one, each message has one sender
- lifecycle: Assigned channel_seq by the channel owner, immutable after durable append, retained 90 days, and deduplicated on (channel_id, message_id). The composite primary key is (channel_id, message_id), with unique (channel_id, channel_seq); rows are hash-partitioned by channel_id so both keys include the partition key and PostgreSQL can enforce them per channel.

**stream_cursor**
- id: stream_cursor
- purpose: Tracks the last channel sequence a stream connection received so SSE resume and replay are deterministic.
- connection_id (uuid, not null)
- channel_id (uuid, foreign key, not null)
- last_channel_seq (bigint, not null)
- updated_at (timestamp, not null)
- key: (connection_id, channel_id)
- relationship: channel, many-to-one, each cursor tracks one channel
- lifecycle: Updated as frames are written; also carried in SSE Last-Event-ID on reconnect.

**presence_lease**
- id: presence_lease
- purpose: Models a live connection's heartbeat lease for online presence.
- connection_id (uuid, primary key, unique)
- user_id (uuid, foreign key, not null)
- stream_node_id (string, not null)
- expires_at (timestamp, not null)
- key: (connection_id)
- relationship: user, many-to-one, a user may have several connection leases
- lifecycle: Renewed by heartbeat and expired by TTL; online means at least one unexpired lease.

**channel_owner_lease**
- id: channel_owner_lease
- purpose: Grants one channel owner shard the right to sequence appends for a channel.
- channel_id (uuid, primary key, unique)
- owner_id (string, not null)
- lease_expires_at (timestamp, not null)
- fencing_token (bigint, not null)
- key: (channel_id)
- relationship: channel, one-to-one, one owner lease per channel
- lifecycle: Renewed by the owner; a newer fencing token prevents a stale owner from appending.

### API operations

**POST /channels/{channel_id}/messages** — Send a message.

- id: api_send_message
- request: `{message_id, text}`
- response: `201 {message_id, channel_seq, created_at}; 400 invalid text; 403 not a channel member`
- auth: bearer token from the existing identity service; channel membership is required
- idempotency: message_id is the client idempotency key; a retry returns the original channel_seq and never duplicates the message
- error_semantics: text over 4096 characters returns 400; unknown channel returns 404; non-member returns 403
- consistency: the acknowledgement is returned only after the channel owner commits the append to the replicated partitioned log
- ordering: the single-writer channel owner assigns a monotonically increasing channel_seq per channel
- supports: FR1

**GET /stream** — Open the SSE receive stream.

- id: api_sse_stream
- interface_type: sse
- path_or_name: /stream
- request: `{channel_ids, cursors}` plus the SSE Last-Event-ID header
- response: `text/event-stream frames {event_id, channel_id, channel_seq, message_id, sender_id, text, created_at} and presence events {channel_id, user_id, status}`
- auth: bearer token; only channels the user belongs to are subscribed
- error_semantics: unknown cursor returns 400 with the earliest retained channel_seq
- consistency: resume replays missed channel_seq values from the partitioned log before live frames
- ordering: frames for a channel arrive in channel_seq order; duplicate message_id values are possible at least once and clients deduplicate
- supports: FR2, FR4

**GET /channels/{channel_id}/messages** — Load recent channel history.

- id: api_get_history
- request: `{before_seq?}` with a page size of at most 100 messages
- response: `200 {messages: [{message_id, channel_seq, sender_id, text, created_at}], next_before_seq}; 403 not a channel member`
- auth: bearer token; requester must be a member
- pagination: cursor pagination by before_seq with a default and maximum page of 100 messages
- ordering: descending channel_seq within the 90-day retention window
- supports: FR3

**GET /channels/{channel_id}/presence** — Read channel presence.

- id: api_get_presence
- response: `200 {members: [{user_id, status: online or offline}]}; 403 not a channel member`
- auth: bearer token; requester must be a member
- consistency: presence derives from unexpired connection leases and converges within the heartbeat TTL
- supports: FR4

### Data flow

| Step ID | Description |
| --- | --- |
| DF1 | The write API validates membership and text, routes to the channel owner shard, which assigns the next channel_seq and group-commits the append into the channel's hash partition under the unique constraints, then returns an acknowledgement. |
| DF2 | Each stream node tracks local SSE connections and cursors, batch-polls the partitioned log every 100 ms for subscribed channels, coalesces up to 50 ms of new channel_seq values into one encoded batch, and writes the shared batch to each local socket; a hot channel gets a dedicated stream-node pool sized in E3 so other channels are unaffected. |
| DF3 | On reconnect the client sends Last-Event-ID or cursors; the stream node replays missed channel_seq values from the log in order and the client deduplicates by message_id. |
| DF4 | Stream nodes renew short-TTL presence leases on heartbeat and propagate presence deltas only to channel members through the same stream path. |
| DF5 | History reads query replicas of the channel-hash-partitioned log by channel_id and channel_seq; a batched retention job deletes rows older than 90 days using a created_at index. |

## Phase 3 — Architecture

Nodes:

| id | role | custom_role_name | label | technology | subtitle | icon_key | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| client | client | | Chat Client | Web / mobile | Uses SSE for receive and REST for send and history | | Reconnects with backoff and jitter using Last-Event-ID cursors |
| edge_gateway | api_gateway | | Edge Gateway | Envoy | TLS, auth, and routing | | Authenticates tokens from the existing identity service; Routes REST and SSE traffic to stateless nodes |
| identity | external_system | | Identity Service | Existing SSO | Issues signed user tokens | | Account creation and password management are out of scope |
| write_api | service | | Write API | Go | Stateless send, history, and presence API | | Validates membership and 4096-character text limit; Routes appends to the channel owner shard |
| channel_owners | service | | Channel Owners | Go | Sharded single-writer sequencers with leases | | Consistent-hash shard owns channel sequencing and group-commits appends; Leases carry fencing tokens so a stale owner cannot append |
| partitioned_log | database | | Partitioned Message Log | Postgres | Hash-partitioned by channel_id with replicas and retention index | | Hash-partitioned by channel_id so unique (channel_id, message_id) and (channel_id, channel_seq) include the partition key; Durable group commit precedes acknowledgement and a created_at-indexed batched purge removes rows older than 90 days |
| directory_store | database | | Directory Store | Postgres | Channels and memberships | | Membership lookups are cached at the edge and API |
| stream_nodes | service | | Stream Nodes | Go | Stateless SSE endpoints that pull batches | | Polls new channel_seq batches only for channels with local subscribers; Coalesces up to 50 ms into one shared encoded batch per local socket and scales a hot channel across a dedicated stream-node pool with per-channel isolation |
| presence_store | cache | | Presence Leases | Redis Cluster | Connection heartbeat leases with TTL | | Heartbeat renews lease TTL and expired leases mark offline; Presence deltas are scoped to channel members |

Edges:

| id | source → target | label | protocol | custom_protocol_name | interaction_pattern | custom_interaction_name | purpose | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| e_api | client → edge_gateway | REST calls | http_rest | | synchronous | | Send, history, and presence requests | |
| e_sse | client → edge_gateway | SSE stream | sse | | streaming | | Receive stream with cursors and Last-Event-ID resume | |
| e_write_route | edge_gateway → write_api | REST route | http_rest | | synchronous | | Route stateless write and history calls | |
| e_stream_route | edge_gateway → stream_nodes | SSE route | sse | | streaming | | Route authenticated SSE connections to a stream node | |
| e_auth | write_api → identity | Verify token | http_rest | | synchronous | | Validate bearer tokens from the existing identity service | |
| e_owner | write_api → channel_owners | Append channel | grpc | | synchronous | | Route an append to the channel owner shard | |
| e_members | write_api → directory_store | Check membership | sql | | synchronous | | Validate channel membership and authorized reads | |
| e_append | channel_owners → partitioned_log | Group-commit append | sql | | synchronous | | Durable append assigns channel_seq before acknowledgement | |
| e_history | write_api → partitioned_log | Read history | sql | | synchronous | | Read recent messages from replicas by cursor | |
| e_poll | stream_nodes → partitioned_log | Poll new rows | sql | | synchronous | | Batch-poll new channel_seq rows for locally subscribed channels | |
| e_heartbeat | stream_nodes → presence_store | Renew / read presence | redis | | synchronous | | Renew heartbeat leases and read scoped presence state | |
| e_presence_notify | presence_store → stream_nodes | Presence delta | redis | | asynchronous | | Notify subscribed stream nodes of presence changes | |
| e_push | stream_nodes → client | Push SSE frames | sse | | streaming | | Push ordered message and presence frames from the shared frame buffer | |

## Deep Dive transcript

### Probe 1 — Pull-based delivery for a large channel

- concern_id: large_channel_fanout
- topic: Fan-out & message delivery
- category: Fan-out & message delivery
- stress_scenario_id: SS_LARGE_CHANNEL
- references: graph_node:stream_nodes; graph_node:partitioned_log; estimate:E3
- status: completed

> **INTERVIEWER:** One channel grows to 100,000 members and runs at 5,000 messages/s. There is no Kafka broker or fan-out worker tier. Walk me through how delivery stays within the latency target.
>
> **CANDIDATE:** The write owner for that channel group-commits 5,000 appends/s into one hash partition and assigns channel_seq there, so ingest is a single sequential append path, not a per-member fan-out. I would first size the inherent egress: if all 100,000 members are online and each receives a 200-byte message 5,000 times per second, that is 500 million deliveries/s, or 100 GB/s of payload egress. Shared encoding saves serialization CPU, not bytes, so to meet the 500 ms target for that stated full-online case I carve a dedicated 500-node stream pool for the hot channel out of the same 500,000-connection baseline, at 200 sockets per node. That pool holds the channel's 100,000 online sockets; the remaining 400,000 connections fit on 20 general stream nodes at 20,000 each, so the baseline is still 500,000 connections across 520 nodes rather than 500,000 plus another 100,000. Each hot-pool node polls a 100 ms batch of 500 rows from the log replicas, coalesces 50 ms of messages into one 50 KB shared batch, and writes that batch to its 200 sockets 20 times per second. That is 200 MB/s and 4,000 batched socket writes per node, 800 Gbps of aggregate egress across the pool; the log read side is 500 nodes x 5,000 rows/s, about 500 MB/s spread across replicas. Latency is 100 ms polling plus 50 ms coalescing plus query and write time, inside the 500 ms budget, and because the pool is dedicated to the hot channel, small channels on the general nodes are isolated from it. If a node fails, clients reconnect with cursors and the remaining pool carries the sockets; per-channel budgets trigger pool scale-out before latency degrades.
>
> **INTERVIEWER:** Why choose polling instead of a push fan-out broker?
>
> **CANDIDATE:** A push broker lowers latency and avoids polling, but adds a second stateful delivery tier and per-recipient fan-out state that is harder to isolate for a hot channel, and it still has to carry the same 100 GB/s egress. Pull lets me scale a hot channel horizontally by adding stream nodes that share the log reads and encode one batch per node, with natural backpressure through cursors and a single durable ordering authority. If latency later needs to be under 50 ms, I would add edge push or SSE notification hints without changing the log or ordering model.

### Probe 2 — Stream-node failure and reconnect with cursors

- concern_id: gateway_failure_reconnect
- topic: Connections & failure handling
- category: Connections & failure handling
- stress_scenario_id: SS_RECONNECT_STORM
- references: graph_node:stream_nodes; graph_edge:e_sse; graph_node:presence_store
- status: completed

> **INTERVIEWER:** Five million concurrent connections reconnect after a stream node fails. How do you protect the cluster and keep acknowledged messages intact?
>
> **CANDIDATE:** Stream nodes are stateless apart from their live sockets; durable messages and cursors are in the partitioned log or client Last-Event-ID, so a failed node only forces reconnects. Clients use exponential backoff with jitter against any healthy stream node, and the edge rate limits connection establishment and auth so the storm does not take down the write path. A reconnecting client sends its per-channel cursor and replays missed channel_seq values in order; delivery is at least once, so clients deduplicate by message_id. Presence leases are keyed by connection with short TTL, so leases held by the failed node expire instead of leaving users online forever, and new heartbeats converge presence. Acknowledged messages were committed to the replicated log before the ack, so they survive the node failure.
>
> **INTERVIEWER:** Could replay or polling duplicate messages or reorder them?
>
> **CANDIDATE:** Replay is ordered per channel by channel_seq and the stream node may resend a frame if a client reconnects mid-batch, which is why message_id deduplication is required. Ordering comes from the channel owner's sequence, not arrival time, and the history path reads the same sequence values. The cost of the pull design is that a reconnect storm creates extra read load on replicas, so I would bound replay batch size per connection and back off polling for idle channels.

### Probe 3 — Ordering and dedupe under retried sends

- concern_id: ordering_and_delivery
- topic: Ordering, delivery & idempotency
- category: Ordering, delivery & idempotency
- stress_scenario_id: SS_HOT_CHANNEL
- references: graph_node:channel_owners; graph_edge:e_append; entity:message:fields[3]
- status: completed

> **INTERVIEWER:** A hot channel runs at 5,000 messages/s and clients retry sends after timeouts. How do you guarantee one sequence per accepted message?
>
> **CANDIDATE:** The channel owner shard is the single writer for that channel and holds a fenced lease, so only one owner can assign channel_seq at a time. The channel-hash-partitioned log has composite primary key (channel_id, message_id) and unique (channel_id, channel_seq), both including channel_id: a retry with the same message_id returns the existing sequence, and the append waits for durable group commit before acknowledging. If an owner loses its lease, the new owner starts after the last committed sequence and the old owner's stale fencing token is rejected. Live SSE frames and history both carry the same channel_seq and message_id, so clients order by sequence and ignore duplicate ids.
>
> **INTERVIEWER:** What happens when that single-writer shard cannot keep up?
>
> **CANDIDATE:** The channel is already a hotspot by definition, so group commit batches its appends and backpressures the write API before buffers grow without bound. I would split very large channels only if the product allowed multiple ordering domains, otherwise I would scale the owner vertically, keep separate owners for all other channels, and shed non-critical presence work before delaying message appends. The trade-off is that per-channel ordering has a single-writer ceiling, which is acceptable for the declared 5,000 messages/s stress case.
