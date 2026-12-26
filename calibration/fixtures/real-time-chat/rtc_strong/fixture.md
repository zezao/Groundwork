# Calibration fixture — rtc_strong

> Class: **strong**. A well-reasoned Real-Time Chat submission with per-channel
> ordering, bounded fan-out, reconnect replay, durable acknowledgements, and
> completed Deep Dives. Agent-authored and not board-reviewed.

## Problem prompt

Design a real-time chat service where users can join channels and exchange messages instantly across devices. Users should be able to see recent message history and presence status.

## Phase 1 — Problem & scoping

### Functional requirements

| ID | Priority | Requirement |
| --- | --- | --- |
| FR1 | P0 | A member can send a UTF-8 text message to a channel they belong to and receive an acknowledgement carrying the server-assigned channel sequence. |
| FR2 | P0 | Online channel members receive new messages in real time in channel sequence order. |
| FR3 | P1 | A member joining or reconnecting can load the most recent 100 messages in each channel. |
| FR4 | P1 | Users can see online or offline presence for members of their channels. |

### Non-functional requirements

| ID | Requirement | Metric | Threshold | Unit | Scope |
| --- | --- | --- | --- | --- | --- |
| NFR1 | p99 delivery latency stays within 500 ms for online recipients in the same region. | p99 delivery latency | 500 | ms | online same-region recipients |
| NFR2 | Message-send availability is at least 99.9%. | availability | 99.9 | percent | send path |
| NFR3 | Messages are delivered at least once in per-channel sequence order, and clients deduplicate by message_id. | ordering | — | — | delivery path |
| NFR4 | The service supports the 500,000 concurrent-connection and 20,000 messages/s baselines without dropping acknowledged messages. | concurrent connections | 500000 | connections | whole service |
| NFR5 | Message history is retained for 90 days and history reads sustain 5,000 reads/s. | retention | 90 | days | message store |
| NFR6 | Presence sustains 50,000 presence updates/s with bounded convergence after reconnects. | presence updates | 50000 | updates/s | presence path |

### Assumptions

| ID | Assumption |
| --- | --- |
| A1 | Offline delivery is out of scope: messages stay in the durable log and replay on reconnect, with no push notification or email. |
| A2 | Rate limiting and abuse controls are not specified, so per-connection send limits are configurable at the gateway and can be tightened later. |
| A3 | Only public channels are in scope; group direct messages and other channel types are out of scope. |
| A4 | One region with three availability zones is sufficient; multi-region residency and failover are out of scope. |
| A5 | Presence is best-effort online or offline derived from heartbeat TTL, with no last-seen timestamps or typing indicators. |
| A6 | Editing and deleting messages are out of scope, so accepted messages are immutable. |

### Capacity estimates

| ID | Estimate | Calculation | Implication |
| --- | --- | --- | --- |
| E1 | 500,000 concurrent connections at about 20 KB of gateway state each is about 10 GB across the connection tier. | 500000 x 20000 bytes is about 10 GB; 500000 / 25000 is 20 gateways | Shard long-lived connections across about 20 gateway nodes and keep them off the stateless API workers. |
| E2 | Message ingest is about 4 MB/s raw, about 345 GB/day, and about 31 TB over 90 days. | 20000 messages/s x 200 bytes is 4 MB/s; x 86400 is about 345 GB/day; x 90 is about 31 TB | Partition the durable log and history store by channel and time and purge partitions after 90 days. |
| E3 | A 10,000-member channel at 500 messages/s is 5 million naive deliveries/s; the stress case of 100,000 members at 5,000 messages/s is 500 million naive deliveries/s. | 500 x 10000 = 5000000; 5000 x 100000 = 500000000 | Fan-out must filter to online recipients, batch per gateway, and shard and isolate large channels instead of publishing once per member per message. |
| E4 | Presence at 50,000 updates/s is modest if leases are keyed by connection and deltas are scoped to channel members. | 50000 updates/s x 200 bytes is about 10 MB/s | Use a connection-lease registry with TTL expiry and avoid global presence broadcast. |
| E5 | History reads at 5,000 reads/s for 100 messages each return about 500,000 messages/s, or about 100 MB/s. | 5000 x 100 x 200 bytes is about 100 MB/s | Serve history from a read-optimized store separate from gateway state and message ingest. |

### Clarifications

| ID | Question | Answer | Supporting fact IDs |
| --- | --- | --- | --- |
| C1 | What happens to messages sent to users who are offline? | That is not specified by the problem; you may state an assumption and defend it. | |
| C2 | Are attachments or message threads supported? | Messages are UTF-8 text only, at most 4096 characters; attachments, rich media, and message threads are out of scope. | F_TEXT_ONLY |
| C3 | Is presence shown with last-seen timestamps? | Presence is shown as online or offline only; last-seen timestamps and typing indicators are out of scope. | F_PRESENCE |
| C4 | How long is message history retained? | Message history is retained for 90 days. | F_RETENTION |

## Phase 2 — Core entities & API

### Entities

**channel**
- id: channel
- purpose: A public chat channel that users can join.
- channel_id (uuid, primary key, unique)
- name (string, not null)
- created_at (timestamp, not null)
- key: (channel_id)
- lifecycle: Created once and retained while the channel is active.

**membership**
- id: membership
- purpose: Associates a user with a channel for authorization and presence scoping.
- channel_id (uuid, foreign key, not null)
- user_id (uuid, foreign key, not null)
- joined_at (timestamp, not null)
- key: (channel_id, user_id)
- relationship: channel, many-to-one, each membership belongs to one channel
- relationship: user, many-to-one, each membership belongs to one user
- lifecycle: Created on join and used for membership checks and channel-scoped presence.

**user**
- id: user
- purpose: A signed-in user from the existing identity service.
- user_id (uuid, primary key, unique)
- display_name (string, not null)
- key: (user_id)
- lifecycle: Account creation and password management are out of scope; the identity service owns identity.

**message**
- id: message
- purpose: One immutable text message in a channel.
- message_id (uuid, primary key, unique)
- channel_id (uuid, foreign key, not null)
- sender_id (uuid, foreign key, not null)
- channel_seq (bigint, not null)
- text (string, not null)
- created_at (timestamp, not null)
- key: (channel_id, message_id)
- key: (channel_id, channel_seq)
- relationship: channel, many-to-one, each message belongs to one channel
- relationship: user, many-to-one, each message has one sender
- lifecycle: Immutable after durable append; retained for 90 days; message_id is the client idempotency key and channel_seq is the authoritative per-channel order.

**delivery_cursor**
- id: delivery_cursor
- purpose: Remembers how far each connection has received a channel so reconnect resumes without gaps.
- connection_id (uuid, foreign key, not null)
- user_id (uuid, foreign key, not null)
- channel_id (uuid, foreign key, not null)
- last_channel_seq (bigint, not null)
- updated_at (timestamp, not null)
- key: (connection_id, channel_id)
- relationship: channel, many-to-one, each cursor tracks one channel
- relationship: user, many-to-one, each cursor belongs to one user
- lifecycle: Updated as frames are acknowledged and used to replay missed messages after reconnect.

**presence_lease**
- id: presence_lease
- purpose: Tracks a live connection so online presence can be derived from unexpired leases.
- connection_id (uuid, primary key, unique)
- user_id (uuid, foreign key, not null)
- gateway_id (string, not null)
- expires_at (timestamp, not null)
- key: (connection_id)
- relationship: user, many-to-one, one user may hold several connection leases
- lifecycle: Renewed by heartbeat and expires after a short TTL; online means the user has at least one unexpired lease.

### API operations

**POST /channels/{channel_id}/messages** — Send a text message.

- id: api_send_message
- request: `{message_id, text}`
- response: `201 {message_id, channel_seq, created_at}; 400 invalid or oversized text; 403 not a channel member`
- auth: bearer token from the existing identity service; membership in channel_id is required
- idempotency: message_id is the client idempotency key; a retry returns the original channel_seq and never creates a duplicate message
- error_semantics: text over 4096 characters returns 400; unknown channel returns 404; non-member returns 403
- consistency: the acknowledgement is returned only after the message is durably appended and assigned channel_seq
- ordering: the server assigns a monotonically increasing channel_seq per channel
- supports: FR1

**GET /ws** — Open the real-time receive stream.

- id: api_ws_stream
- interface_type: websocket
- path_or_name: /ws
- request: `{channel_ids, resume_cursors}`
- response: `stream of message frames {channel_id, channel_seq, message_id, sender_id, text, created_at} and presence events {channel_id, user_id, status}`
- auth: bearer token from the existing identity service; only channels the user belongs to are subscribed
- error_semantics: unknown cursor returns 400 with the earliest retained sequence; unauthorized channel subscription is rejected
- consistency: resume replays missed channel_seq values from the durable log before live frames
- ordering: frames for a channel arrive in channel_seq order; duplicates are possible at least once and clients deduplicate by message_id
- supports: FR2, FR4

**GET /channels/{channel_id}/messages** — Load recent channel history.

- id: api_get_history
- request: `{before_seq?}` with a page size of at most 100 messages
- response: `200 {messages: [{message_id, channel_seq, sender_id, text, created_at}], next_before_seq}; 403 not a channel member`
- auth: bearer token; requester must be a channel member
- pagination: cursor pagination by before_seq with a default and maximum page of 100 messages
- ordering: messages are returned in descending channel_seq order within the 90-day retention window
- supports: FR3

**GET /channels/{channel_id}/presence** — Read channel presence.

- id: api_get_presence
- response: `200 {members: [{user_id, status: online or offline}]}; 403 not a channel member`
- auth: bearer token; requester must be a channel member
- consistency: presence is derived from unexpired connection leases and converges within the heartbeat TTL; no last-seen timestamp is returned
- supports: FR4

### Data flow

| Step ID | Description |
| --- | --- |
| DF1 | A send request validates membership and text, deduplicates by channel_id and message_id, appends to the channel's durable log to assign channel_seq, and returns an acknowledgement only after the append is durable. |
| DF2 | Fan-out workers consume each channel partition, filter to online recipients, batch frames per gateway, and push them to the WebSocket gateways holding subscribers. |
| DF3 | On reconnect the client resumes from its last channel_seq cursor; the gateway replays missed messages from the durable log in sequence order and the client deduplicates by message_id. |
| DF4 | Gateways renew per-connection presence leases on heartbeat; expired leases are removed and presence deltas are published only to members of shared channels. |
| DF5 | History reads query the read-optimized store by channel_id and channel_seq within the 90-day window, separate from message ingest. |

## Phase 3 — Architecture

Nodes:

| id | role | custom_role_name | label | technology | subtitle | icon_key | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| client | client | | Chat Client | Web / mobile | Persistent stream plus REST calls | | Reconnects with exponential backoff and jitter and resumes from its last channel_seq |
| api_gateway | api_gateway | | API Gateway | Envoy | TLS, auth, and routing | | Authenticates tokens from the existing identity service; Enforces per-connection rate limits |
| identity | external_system | | Identity Service | Existing SSO | Issues signed user tokens | | Account creation and password management are out of scope |
| chat_api | service | | Chat API | FastAPI | Stateless send, history, and presence API | | Validates membership and 4096-character text limit; Acknowledges only after the durable append |
| ws_gateway | service | | WebSocket Gateway | Go | Stateful connections across about 20 nodes | | Holds connections and per-connection channel cursors; Batches outbound frames and closes slow connections to replay from cursor |
| message_log | event_broker | | Message Log | Kafka | Partitioned by channel_id with replication factor 3 | | Durable acks=all append assigns the per-channel channel_seq; Retains 90 days and supports replay from a cursor |
| fanout_workers | worker | | Fan-out Workers | Go | Sharded per-channel consumer pool | | Filters to online recipients before fan-out; Isolates hot channels with bounded per-channel queues and backpressure |
| history_projector | worker | | History Projector | Go | Consumes the message log | | Upserts messages by channel_id and channel_seq into the history store |
| history_store | database | | History Store | Cassandra | Partitioned by channel_id and time | | Serves 100-message history reads at 5000 reads/s; Purges partitions older than 90 days |
| presence_store | cache | | Presence Registry | Redis Cluster | Connection leases with heartbeat TTL | | Stores unexpired connection leases with short TTL; Publishes presence deltas only to channel members |

Edges:

| id | source → target | label | protocol | custom_protocol_name | interaction_pattern | custom_interaction_name | purpose | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| e_api | client → api_gateway | REST calls | http_rest | | synchronous | | Send, history, and presence requests | |
| e_stream | client → api_gateway | Receive stream | websocket | | streaming | | Persistent authenticated receive stream with resume cursor | |
| e_route_ws | api_gateway → ws_gateway | Route stream | websocket | | streaming | | Route a WebSocket session to a gateway that owns the connection | |
| e_send | api_gateway → chat_api | Send / history / presence | http_rest | | synchronous | | Stateless API handling and validation | |
| e_auth | chat_api → identity | Verify token | http_rest | | synchronous | | Validate the bearer token from the existing identity service | |
| e_append | chat_api → message_log | Durable append | kafka | | synchronous | | Append assigns channel_seq and the send waits for the durable acknowledgement | |
| e_consume | message_log → fanout_workers | Consume channel | kafka | | asynchronous | | Sharded per-channel consumption with bounded queues | |
| e_push | fanout_workers → ws_gateway | Push frames | grpc | | streaming | | Deliver batched channel frames to gateways holding online subscribers | |
| e_deliver | ws_gateway → client | Deliver frames | websocket | | streaming | | Push ordered message and presence frames to the client | |
| e_project | message_log → history_projector | Project messages | kafka | | asynchronous | | Build the read-optimized history store | |
| e_upsert | history_projector → history_store | Upsert history | sql | | asynchronous | | Write messages by channel_id and channel_seq | |
| e_history_read | chat_api → history_store | Read history | sql | | synchronous | | Serve the latest 100 messages by cursor | |
| e_heartbeat | ws_gateway → presence_store | Renew lease | redis | | synchronous | | Update connection lease TTL on heartbeat | |
| e_presence_delta | presence_store → fanout_workers | Presence delta | redis | | asynchronous | | Publish presence changes scoped to channel members | |

## Deep Dive transcript

### Probe 1 — Large-channel fan-out

- concern_id: large_channel_fanout
- topic: Fan-out & message delivery
- category: Fan-out & message delivery
- stress_scenario_id: SS_LARGE_CHANNEL
- references: graph_node:fanout_workers; graph_node:message_log; estimate:E3
- status: completed

> **INTERVIEWER:** One channel grows to 100,000 members and produces 5,000 messages/s. Walk me through the fan-out path and where it could still fall over.
>
> **CANDIDATE:** The send path still just appends one message to the channel's partition in the message log and acknowledges after durable write, so ingest stays 5,000 appends/s rather than 5,000 times the member count. Fan-out workers consume the channel partition and filter to online recipients before doing any work. For a large channel we shard delivery by gateway, batch frames per gateway connection batch, and keep a bounded per-channel queue so a slow consumer or hot channel cannot starve small channels. I use per-channel worker assignment so one hot channel does not fan out across every partition, and a 500 ms budget is protected by measuring queue wait plus push latency. The remaining risk is a burst to many members on one gateway, which batching and backpressure absorb without dropping acknowledged messages because the durable log can replay from each cursor.
>
> **INTERVIEWER:** What if one gateway is slow or falls behind while the channel is hot?
>
> **CANDIDATE:** The fan-out worker does not hold an unbounded per-gateway buffer. It keeps bounded batches per gateway and, when a gateway or connection is slow, drops outbound frames and lets the connection catch up from its cursor in the log. That trades duplicate work for isolation, and clients already deduplicate by message_id. Other channels and small channels stay on separate worker queues, so the hot channel degrades only itself.

### Probe 2 — Reconnect storm after a gateway failure

- concern_id: gateway_failure_reconnect
- topic: Connections & failure handling
- category: Connections & failure handling
- stress_scenario_id: SS_RECONNECT_STORM
- references: graph_node:ws_gateway; graph_edge:e_stream; graph_node:presence_store
- status: completed

> **INTERVIEWER:** Suppose a gateway fails and five million concurrent connections reconnect at once. What happens and how do you protect the system?
>
> **CANDIDATE:** Clients reconnect with exponential backoff and jitter to any healthy gateway, and the gateway is stateless about message data because the durable log owns messages. Each client resumes with its last channel_seq cursor, so replay only fetches what was missed rather than replaying channel history. Clients deduplicate by message_id because delivery is at least once. Presence leases are keyed by connection with a short TTL, so old leases expire instead of staying online forever, and new heartbeats converge presence once connections settle. A reconnect storm is mostly a connection-establishment and auth load problem, so the gateway fleet is sized across three availability zones and rate limits new connections and auth checks without rejecting already established channels.
>
> **INTERVIEWER:** How do you avoid losing an acknowledged message during that failure?
>
> **CANDIDATE:** The acknowledgement is sent only after the append is durable in the replicated log. A gateway failure never owns acknowledged messages; it only holds connections and cursors. Replay reads the log from the client's cursor and resumes in channel_seq order, and duplicate suppression by message_id makes retries idempotent for the user.

### Probe 3 — Ordering and idempotent sends on a hot channel

- concern_id: ordering_and_delivery
- topic: Ordering, delivery & idempotency
- category: Ordering, delivery & idempotency
- stress_scenario_id: SS_HOT_CHANNEL
- references: graph_node:message_log; graph_edge:e_append; entity:message:fields[3]
- status: completed

> **INTERVIEWER:** A single channel runs at 5,000 messages/s and clients retry timed-out sends. How do you keep ordering, deduplication, and history consistent?
>
> **CANDIDATE:** The channel partition is the ordering authority and assigns the next channel_seq inside the durable append. The message entity enforces unique (channel_id, message_id), so a retried send returns the original channel_seq instead of creating a duplicate, and unique (channel_id, channel_seq) protects ordering. The live stream and the history store both read from the same sequence values, so the client can display live and history messages by channel_seq and ignore duplicate message_id values. Because the send waits for durable acceptance before acking, a client timeout is safe: either the append happened and a retry gets the same result, or it did not and the retry appends normally.
>
> **INTERVIEWER:** What protects the rest of the system if that channel outgrows its worker?
>
> **CANDIDATE:** Per-channel queues are bounded and report lag; producers receive backpressure instead of unbounded buffering, and the hot channel stays on its own shard while small channels retain separate queues. If consumer lag approaches the latency budget I would shed non-critical work such as presence fan-out before dropping or delaying message fan-out, and the durable log still preserves every acknowledged message for replay.
