# Calibration fixture — rtc_broken

> Class: **broken**. A structurally valid submission whose requirements, API,
> and architecture contradict the declared facts and each other.
> Agent-authored and not board-reviewed.

## Problem prompt

Design a real-time chat service where users can join channels and exchange messages instantly across devices. Users should be able to see recent message history and presence status.

## Phase 1 — Problem & scoping

### Functional requirements

| ID | Priority | Requirement |
| --- | --- | --- |
| FR1 | P0 | A user can send a message and receive an immediate acknowledgement before the message is stored. |
| FR2 | P0 | Clients sort messages by their local device timestamp. |
| FR3 | P1 | A user can view all messages ever sent in a channel. |

### Non-functional requirements

| ID | Requirement | Metric | Threshold | Unit | Scope |
| --- | --- | --- | --- | --- | --- |
| NFR1 | Delivery p99 latency stays under 100 ms for every member of the channel. | p99 delivery latency | 100 | ms | every member |
| NFR2 | Message-send availability is 99 percent. | availability | 99 | percent | send path |
| NFR3 | Every send synchronously writes to every member connection before acknowledging while keeping p99 under 100 ms. | p99 delivery latency | 100 | ms | send path |
| NFR4 | Messages stay in memory and are flushed every 60 seconds so history is kept for 90 days. | retention | 90 | days | message store |

### Assumptions

| ID | Assumption |
| --- | --- |
| A1 | Device clocks are close enough for ordering, so no server sequence is needed. |
| A2 | Every retry creates a new message because client message ids are not stored. |
| A3 | Offline users do not matter, so messages only need to live in the server's memory. |
| A4 | Presence is computed by polling every member of every channel once per second. |

### Capacity estimates

| ID | Estimate | Calculation | Implication |
| --- | --- | --- | --- |
| E1 | 20,000 messages/s at 200 bytes is about 4 GB/s, so one disk stores about 345 TB/day. | 20000 x 200 is 4000000 bytes/s | Storage is effectively unlimited. |
| E2 | A 10,000-member channel at 500 messages/s needs 5 million deliveries/s, so one broadcast thread is enough. | 500 x 10000 is 5000000 | A single process can loop over every member synchronously. |

## Phase 2 — Core entities & API

### Entities

**channel**
- id: channel
- purpose: A public channel that contains messages and a member list.
- channel_id (uuid, primary key, unique)
- name (string, not null)
- members (list, not null)
- key: (channel_id)

**message**
- id: message
- purpose: A message posted in a channel.
- message_id (uuid, primary key, unique)
- channel_id (uuid, not null)
- sender_id (uuid, not null)
- body (string, not null)
- client_timestamp (timestamp, not null)
- key: (message_id)
- relationship: channel, many-to-one, each message belongs to one channel
- lifecycle: Kept in memory and snapshotted periodically.

**presence**
- id: presence
- purpose: A polled online flag for a channel member.
- channel_id (uuid, not null)
- user_id (uuid, not null)
- status (string, not null)
- key: (channel_id, user_id)
- relationship: channel, many-to-one, each presence row belongs to one channel

### API operations

**POST /channels/{channel_id}/messages** — Send a message.

- id: api_send_message
- request: `{text, client_timestamp}`
- response: `202 {message_id}`
- auth: none
- idempotency: none; every retry creates a new message
- error_semantics: text over 4096 characters is truncated
- consistency: acknowledged immediately before any durable write
- ordering: clients sort by client_timestamp
- supports: FR1

**GET /ws** — Open a WebSocket stream.

- id: api_ws_stream
- interface_type: websocket
- path_or_name: /ws
- request: `{channel_id}`
- response: `stream of messages in arrival order`
- auth: none
- error_semantics: disconnect on any error
- ordering: arrival order with no resume cursor
- supports: FR2

**GET /channels/{channel_id}/messages** — Load channel history.

- id: api_get_history
- response: `200 {messages: all messages ever sent}`
- auth: none
- pagination: none; returns the entire channel
- supports: FR3

**GET /channels/{channel_id}/presence** — Read polled presence.

- id: api_get_presence
- response: `200 {members: [{user_id, status}]}`
- auth: none

## Phase 3 — Architecture

Nodes:

| id | role | custom_role_name | label | technology | subtitle | icon_key | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| client | client | | Chat Client | Web / mobile | Keeps one socket open | | Orders messages by local clock time |
| chat_server | service | | Chat Server | Node.js | One process handles every channel | | Acknowledges sends before writing to disk; Synchronously broadcasts every message to every member in one loop |
| presence_cache | cache | | Presence Cache | Redis | Polled once per second | | Scans every channel member to compute presence; No TTL or heartbeat expiry |
| message_snapshot | database | | Message Snapshot Store | Postgres | Snapshot every 60 seconds | | Not on the send path, so recent messages are not durable; Single unpartitioned table |

Edges:

| id | source → target | label | protocol | custom_protocol_name | interaction_pattern | custom_interaction_name | purpose | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| e_send | client → chat_server | Send message | http_rest | | synchronous | | Send and receive an immediate acknowledgement | |
| e_stream | client → chat_server | Receive stream | websocket | | streaming | | Receive messages and polled presence | |
| e_broadcast | chat_server → client | Broadcast | websocket | | streaming | | Synchronously deliver to every member before acknowledging | |
| e_snapshot | chat_server → message_snapshot | Snapshot | sql | | asynchronous | | Snapshot messages every 60 seconds | |
| e_presence | chat_server → presence_cache | Poll presence | redis | | synchronous | | Poll every member to compute presence | |

## Deep Dive transcript

### Probe 1 — Large channel on one synchronous server

- concern_id: large_channel_fanout
- topic: Fan-out & message delivery
- category: Fan-out & message delivery
- stress_scenario_id: SS_LARGE_CHANNEL
- references: graph_node:chat_server; graph_node:presence_cache; estimate:E2
- status: completed

> **INTERVIEWER:** One channel grows to 100,000 members and runs at 5,000 messages/s. Walk me through what happens on the send path and the fan-out loop.
>
> **CANDIDATE:** The single server keeps the channel in memory and loops over the 100,000 connections synchronously. At 5,000 messages/s that is 500 million deliveries, but the Node event loop is fast and a bigger machine will handle it. I acknowledge the send before writing to disk so senders stay fast, and clients use their own clocks to sort messages. One broadcast thread is enough because all channels share the same process.
>
> **INTERVIEWER:** Does that meet the 500 ms p99 delivery target and keep acknowledged messages durable if the server crashes?
>
> **CANDIDATE:** The product cares more about instant acknowledgement than durability, so a periodic snapshot every 60 seconds is enough. If the server crashes, clients can resend and get new messages. Ordering by client clock is fine because devices are synchronized closely enough.
