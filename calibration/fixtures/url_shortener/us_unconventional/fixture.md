# Calibration fixture — us_unconventional

> Class: **unconventional_valid**. A defensible design that deliberately differs
> from the reference: allocator-assigned permuted codes, a KV link store, and an
> edge-first redirect path instead of random codes plus a Redis cache-aside tier.

## Problem prompt

Design a service that turns long URLs into short links and redirects visitors from
the short link to the original URL. Users should be able to see basic usage
statistics for their links.

## Phase 1 — Problem & scoping

### Functional requirements

| ID | Priority | Requirement |
| --- | --- | --- |
| FR1 | P0 | A user can submit a long URL and receive a 7-character short code and short link. |
| FR2 | P0 | A visitor who opens a short link is redirected to the original URL with an HTTP 3xx response. |
| FR3 | P1 | A user can view total and per-day click counts for a short link. |

### Non-functional requirements

| ID | Requirement | Metric | Threshold | Unit | Scope |
| --- | --- | --- | --- | --- | --- |
| NFR1 | Redirect p99 latency stays under 100 ms at the 5,800 redirects/s peak. | p99 latency | 100 | ms | redirect path |
| NFR2 | Redirect availability is at least 99.99% across three availability zones. | availability | 99.99 | percent | redirect path |
| NFR3 | Click statistics lag by at most 5 minutes and never block a redirect. | statistics lag | 5 | minutes | analytics path |
| NFR4 | A new link resolves on the first read after create returns. | read-after-write | — | — | create to redirect |

### Assumptions

| ID | Assumption |
| --- | --- |
| A1 | A click is a successful redirect, and at-least-once duplicates may over-count slightly. |
| A2 | There are no accounts, so stats access is unauthenticated in V1. |
| A3 | A single region with three availability zones is enough; multi-region is out of scope. |
| A4 | Redirects use 302 so the CDN can cache briefly without permanent browser caching. |
| A5 | Creation is rate-limited per source IP at the edge. |
| A6 | Links are retained indefinitely, with cold data archived rather than deleted. |

### Capacity estimates

| ID | Estimate | Calculation | Implication |
| --- | --- | --- | --- |
| E1 | 100,000,000 redirects/day is about 1,160 req/s average and 5,800 req/s at 5x peak. | 100000000 / 86400 is about 1160; 1160 x 5 is about 5800 | The edge must absorb peak reads; origin capacity is sized for misses. |
| E2 | 1,000,000 new links/day is about 12 writes/s average. | 1000000 / 86400 is about 12 | The allocator and KV write path are write-light at baseline. |
| E3 | Link records grow about 37 GB/year at 100 bytes each. | 1000000 x 100 x 365 is about 36.5 GB | Archive cold months and keep the live KV small. |
| E4 | One hot link can reach 5,000 redirects/s, 100x the 50/s baseline. | 5000 / 50 is 100 | CDN request collapsing is the primary hot-key defense. |

## Phase 2 — Core entities & API

### Entities

**link**
- id: link
- purpose: Maps a short code to its original URL and creation time.
- code (string, 7 chars, primary key, unique)
- long_url (string, not null)
- created_at (timestamp, not null)
- key: (code)
- lifecycle: Immutable and non-expiring; cold records move to archived snapshots.

**code_lease**
- id: code_lease
- purpose: Records the keyed counter ranges leased to each application server.
- lease_id (string, primary key, unique)
- allocator_id (string)
- start_value (integer)
- end_value (integer)
- key: (lease_id)
- lifecycle: A lease is durable; a crashed holder wastes its remaining range, which is acceptable at this key-space size.

**click_rollup**
- id: click_rollup
- purpose: Daily click totals derived from the event stream.
- code (string)
- day (date)
- count (integer)
- key: (code, day)
- relationship: link, many-to-one, rollups reference one link
- lifecycle: Recomputed from at-least-once events; may over-count slightly.

### API operations

**POST /links** — Create a short link with an allocator-assigned code.

- request: `{long_url}`
- response: `201 {code, short_url}; 400 invalid URL`
- auth: none
- idempotency: an optional Idempotency-Key returns the original code on retry
- consistency: strong read-after-write in the local region before returning
- supports: FR1

**GET /{code}** — Return a CDN-cacheable redirect.

- response: `302 Location: long_url; 404 unknown code`
- auth: none
- consistency: the first read after create misses the CDN and reads the KV store consistently
- supports: FR2

**GET /links/{code}/stats** — Return daily click totals.

- response: `200 {total, daily: [{day, count}]}`
- auth: none in V1 because ownership is not authenticated
- pagination: none in V1; the daily window is the last 90 days
- supports: FR3

## Phase 3 — Architecture

Nodes:

| id | role | custom_role_name | label | technology | subtitle | icon_key | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| browser | client | | Browser | — | — | — | — |
| cdn | cdn | | CDN | CloudFront | Caches 302s and collapses concurrent misses | | Hot codes are served at the edge with short TTLs |
| redirect_service | service | | Redirect Service | FastAPI | Stateless across three availability zones | | Keeps a per-node LRU so repeated hot codes avoid the KV store |
| code_allocator | service | | Code Allocator | — | Leases keyed code ranges | | Hands each server disjoint counter blocks and survives restarts |
| link_kv | database | | Link KV Store | DynamoDB global table | Strong local read-after-write | | Uniqueness is enforced by conditional puts on code |
| click_stream | event_broker | | Click Stream | Kinesis | Buffered asynchronous producer | | Bounded buffer drops events instead of slowing redirects |
| rollup_worker | worker | | Rollup Worker | — | Aggregates click events | | Idempotent upserts and lag monitoring against 5 minutes |
| analytics_db | database | | Analytics Store | Redshift | Separate growth and query load | | Stats queries never touch the link store |

Edges:

| id | source → target | label | protocol | custom_protocol_name | interaction_pattern | custom_interaction_name | purpose | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| e_create | browser → redirect_service | Create / stats | http_rest | | synchronous | | Client creates links and reads stats | |
| e_redirect | browser → cdn | Redirect | http_rest | | synchronous | | Redirect request hits the edge | |
| e_origin | cdn → redirect_service | Cache miss | http_rest | | synchronous | | Edge forwards a collapsed miss to origin | |
| e_lease | redirect_service → code_allocator | Lease code block | grpc | | synchronous | | Obtain a range of unique counter values | |
| e_write | redirect_service → link_kv | Write link | custom | dynamodb | synchronous | | Conditional put under the unique code constraint | |
| e_read | redirect_service → link_kv | Read link | custom | dynamodb | synchronous | | Strong read on a CDN and local-cache miss | |
| e_emit | redirect_service → click_stream | Emit click | custom | kinesis | asynchronous | | Redirect returns without waiting for the stream | |
| e_consume | click_stream → rollup_worker | Consume click | custom | kinesis | asynchronous | | Pull events for aggregation | |
| e_rollup | rollup_worker → analytics_db | Upsert daily totals | sql | | asynchronous | | Build bounded-lag rollups | |
| e_stats | redirect_service → analytics_db | Read stats | sql | | synchronous | | Serve totals without touching the redirect store | |

## Deep Dive transcript

### Probe 1 — Code allocation under a creation surge

- concern_id: key_generation_collision
- topic: Key generation and uniqueness
- category: Key generation & uniqueness
- stress_scenario_id: SS_LINK_CREATION_SURGE
- references: graph_node:code_allocator; graph_node:link_kv; entity:link:fields[0]
- status: completed

> **INTERVIEWER:** Creation jumps to 100,000,000/day. How does the allocator keep codes unique, and what happens if one allocator dies?
>
> **CANDIDATE:** Each allocator leases durable blocks of sequence numbers to a server, and the server encodes the number into 7 base62 characters with a keyed format-preserving permutation. Uniqueness comes from disjoint leases, not from a collision retry loop; the KV conditional put is only a backstop. If an allocator dies, its remaining range is simply skipped, which is fine because the space is enormous. At the surge rate the bottleneck is the lease rate and KV write throughput, so I would run several allocators with disjoint ranges and add write shards.
>
> **INTERVIEWER:** Why not random codes with a unique constraint?
>
> **CANDIDATE:** That is a valid alternative. I chose the allocator because it removes the retry loop under write pressure and the permutation makes the codes hard to enumerate. The cost is a more complex allocator and a small amount of wasted key space.

### Probe 2 — Hot key at the edge

- concern_id: hot_link_read_concentration
- topic: Hot/viral short URLs
- category: Traffic concentration & caching
- stress_scenario_id: SS_HOT_LINK
- references: graph_node:cdn; graph_node:redirect_service; graph_edge:e_origin
- status: completed

> **INTERVIEWER:** One code reaches 5,000 redirects/s. There is no Redis tier. Where does the load go?
>
> **CANDIDATE:** The CDN serves the 302 for the hot code from the edge, and its request collapsing means a burst of concurrent misses for the same object still produces one origin fetch per edge location. At origin, the redirect service keeps a local LRU, so even a miss storm for the same code does not multiply KV reads. The KV store is only hit for codes that are not hot at that edge.
>
> **INTERVIEWER:** What if the hot code is not cacheable or the CDN is bypassed?
>
> **CANDIDATE:** Then we fall back to origin capacity and single-flight per node. That is weaker than an edge cache, which is why I would monitor origin miss rate. The design is explicitly betting on cacheable 302s for the hot path; if the product later required personalized redirects, this edge-first choice would need a different caching layer.

### Probe 3 — Analytics isolation

- concern_id: analytics_off_critical_path
- topic: Analytics isolation
- category: Analytics & reliability
- stress_scenario_id: SS_CLICK_SURGE
- references: graph_edge:e_emit; graph_node:click_stream; graph_node:analytics_db
- status: completed

> **INTERVIEWER:** Click events rise to 50,000/s. How do redirects stay fast and stats stay within five minutes?
>
> **CANDIDATE:** The producer buffers events in memory and never blocks the redirect; when the buffer fills we shed analytics events and alert instead of adding latency. The rollup workers scale with partitions and write to a separate analytics store. The five-minute lag is met by tuning consumer parallelism and batch size, and if the stream is down the redirect path is unaffected.
>
> **INTERVIEWER:** Shedding events means statistics are wrong. Is that acceptable?
>
> **CANDIDATE:** The problem does not define exact click semantics, and the requirement is bounded lag, not exactness. I would rather under-count stats during an extreme surge than violate the redirect NFR. I would report the shed count so the number is honest.
