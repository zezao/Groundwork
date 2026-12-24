# Calibration fixture — rtc_mediocre

> Class: **mediocre**. A plausible Real-Time Chat submission with real gaps and
> Deep Dives skipped, so coverage disclosure is exercised. Agent-authored and
> not board-reviewed.

## Problem prompt

Design a real-time chat service where users can join channels and exchange messages instantly across devices. Users should be able to see recent message history and presence status.

## Phase 1 — Problem & scoping

### Functional requirements

| ID | Priority | Requirement |
| --- | --- | --- |
| FR1 | P0 | A user can send a message to a channel. |
| FR2 | P0 | Connected channel members see new messages. |
| FR3 | P2 | A member can load recent messages from a channel. |
| FR4 | P2 | Users can see whether channel members are online. |

### Non-functional requirements

| ID | Requirement | Metric | Threshold | Unit | Scope |
| --- | --- | --- | --- | --- | --- |
| NFR1 | Messages should be delivered in under 500 ms at p99 for connected members. | p99 delivery latency | 500 | ms | connected members |
| NFR2 | The chat service should stay highly available. | — | — | — | whole service |
| NFR3 | Messages must arrive in order. | — | — | — | delivery |
| NFR4 | Presence should update quickly. | — | — | — | presence |

### Assumptions

| ID | Assumption |
| --- | --- |
| A1 | Offline delivery is not handled; messages are delivered only to users who are currently connected. |
| A2 | Presence is updated when a user connects or disconnects, and stale entries clear when the user returns. |
| A3 | Channels are public and group direct messages are out of scope. |
| A4 | Rate limiting is not implemented in V1. |

### Capacity estimates

| ID | Estimate | Calculation | Implication |
| --- | --- | --- | --- |
| E1 | 20,000 messages/s at 200 bytes each is about 4 MB/s. | 20000 x 200 is 4000000 bytes/s | Store messages in a single Postgres table and add indexes when it gets slow. |
| E2 | 500,000 concurrent connections fits on about 5 WebSocket servers at 100,000 connections each. | 500000 / 100000 is 5 | Run five WebSocket servers and share channels through the chat service. |

## Phase 2 — Core entities & API

### Entities

**channel**
- id: channel
- purpose: A public channel that contains messages.
- channel_id (uuid, primary key, unique)
- name (string, not null)
- created_at (timestamp, not null)
- key: (channel_id)

**message**
- id: message
- purpose: A message posted in a channel.
- message_id (uuid, primary key, unique)
- channel_id (uuid, not null)
- sender_id (uuid, not null)
- text (string, not null)
- created_at (timestamp, not null)
- key: (message_id)
- relationship: channel, many-to-one, each message belongs to one channel
- lifecycle: Stored in the message table and read back for history.

**presence**
- id: presence
- purpose: Records whether a user is currently online in a channel.
- user_id (uuid, not null)
- channel_id (uuid, not null)
- online (boolean, not null)
- key: (user_id, channel_id)
- relationship: channel, many-to-one, each presence row belongs to one channel

### API operations

**POST /channels/{channel_id}/messages** — Send a message.

- id: api_send_message
- request: `{text}`
- response: `201 {message_id}`
- auth: bearer token; channel membership is required
- idempotency: not specified
- supports: FR1

**GET /ws** — Open a WebSocket stream.

- id: api_ws_stream
- interface_type: websocket
- path_or_name: /ws
- request: `{channel_ids}`
- response: `stream of {message_id, channel_id, text}`
- auth: bearer token
- error_semantics: invalid token closes the socket

**GET /channels/{channel_id}/messages** — Load recent channel messages.

- id: api_get_history
- response: `200 {messages: [{message_id, channel_id, sender_id, text, created_at}]}`
- auth: bearer token; channel membership is required
- pagination: returns the latest messages in the response without a cursor
- supports: FR3

**GET /channels/{channel_id}/presence** — Read online members.

- id: api_get_presence
- response: `200 {online: [user_id]}`
- auth: bearer token
- supports: FR4

## Phase 3 — Architecture

Nodes:

| id | role | custom_role_name | label | technology | subtitle | icon_key | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| client | client | | Chat Client | Web / mobile | Keeps one WebSocket open | | Sends messages over HTTP and receives them over the socket |
| chat_server | service | | Chat Server | FastAPI | Handles HTTP and WebSocket traffic | | Broadcasts each message to connected members in memory |
| message_db | database | | Message Database | Postgres | Stores channels and messages in one table | | No per-channel sequence column and no client idempotency key |
| presence_cache | cache | | Presence Cache | Redis | Stores online flags | | Updated on connect and disconnect without a heartbeat TTL |

Edges:

| id | source → target | label | protocol | custom_protocol_name | interaction_pattern | custom_interaction_name | purpose | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| e_send | client → chat_server | Send / history | http_rest | | synchronous | | Client sends messages and loads history | |
| e_ws | client → chat_server | Receive stream | websocket | | streaming | | Persistent connection for new messages | |
| e_db | chat_server → message_db | Read / write messages | sql | | synchronous | | Store and load messages | |
| e_presence | chat_server → presence_cache | Update presence | redis | | synchronous | | Set online flags on connect and disconnect | |
| e_broadcast | chat_server → client | Broadcast message | websocket | | streaming | | Push each new message to connected channel members | |
