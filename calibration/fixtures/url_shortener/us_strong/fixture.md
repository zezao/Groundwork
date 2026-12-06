# Calibration fixture — us_strong

> Class: **strong**. A well-reasoned URL Shortener submission with trade-offs,
> hot-key handling, analytics isolation, and completed Deep Dives.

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
| FR3 | P1 | A user can view the total click count and a per-day breakdown for a short link. |

### Non-functional requirements

| ID | Requirement | Metric | Threshold | Unit | Scope |
| --- | --- | --- | --- | --- | --- |
| NFR1 | Redirect p99 latency stays under the 100 ms budget at the 5x peak of 5,800 redirects/s. | p99 latency | 100 | ms | redirect path |
| NFR2 | Redirect availability is at least 99.99% during cache loss and store failover. | availability | 99.99 | percent | redirect path |
| NFR3 | Click statistics may lag by at most 5 minutes and never add work to the redirect request. | statistics lag | 5 | minutes | analytics path |
| NFR4 | A newly created link resolves immediately after the create call returns. | read-after-write | — | — | create to redirect |

### Assumptions

| ID | Assumption |
| --- | --- |
| A1 | A click is any successful redirect. Bot filtering and deduplication are out of scope, so counts may over-count slightly. |
| A2 | There are no accounts, so link creation is anonymous and the stats endpoint is unauthenticated in V1. |
| A3 | Link creation is rate-limited per source IP at the edge. The exact limits are an implementation detail. |
| A4 | Links and click data are retained indefinitely; archival is not part of V1. |
| A5 | A single region with three availability zones is enough; multi-region is out of scope. |
| A6 | The redirect status is 302 so browsers do not cache a mapping permanently. |

### Capacity estimates

| ID | Estimate | Calculation | Implication |
| --- | --- | --- | --- |
| E1 | 100,000,000 redirects/day is about 1,160 req/s average and about 5,800 req/s at 5x peak. | 100000000 / 86400 is about 1160; 1160 x 5 is about 5800 | Size the redirect fleet and cache for peak, not average. |
| E2 | 1,000,000 new links/day is about 12 writes/s average. | 1000000 / 86400 is about 12 | One primary write path is sufficient; partition the table by month as it grows. |
| E3 | Link records grow about 37 GB/year at 100 bytes per record. | 1000000 x 100 x 365 is about 36.5 GB | Partition the link table by time and keep analytics in a separate store. |
| E4 | One viral link can reach 5,000 redirects/s, 100x the 50/s baseline. | 5000 / 50 is 100 | Per-key coalescing and cache isolation matter more than average throughput. |

### Clarifications

| ID | Question | Answer | Supporting fact IDs |
| --- | --- | --- | --- |
| C1 | What counts as a click? | That is not specified by the problem; you may state an assumption and defend it. | |
| C2 | Do links ever expire? | Links do not expire in V1. | F_LINK_EXPIRY |

## Phase 2 — Core entities & API

### Entities

**link**
- id: link
- purpose: Maps a short code to its original URL and creation time.
- code (string, 7 chars, primary key, unique)
- long_url (string, not null)
- created_at (timestamp, not null)
- key: (code)
- lifecycle: Immutable after creation; links do not expire or change.

**click_daily**
- id: click_daily
- purpose: Daily rollup of click counts per short code.
- code (string, foreign key)
- day (date)
- count (integer)
- key: (code, day)
- relationship: link, one-to-many, one link has many daily rows
- lifecycle: Upserted by the aggregator and may lag up to 5 minutes.

**click_event**
- id: click_event
- purpose: Append-only event consumed to build daily counts.
- event_id (string, primary key, unique)
- code (string)
- occurred_at (timestamp)
- key: (event_id)
- relationship: link, many-to-one, each event belongs to one link
- lifecycle: Durable in the stream until the retention window passes.

### API operations

**POST /links** — Create a short link.

- request: `{long_url, idempotency_key?}`
- response: `201 {code, short_url}; 400 invalid URL`
- auth: none
- idempotency: a client-supplied idempotency key returns the same code on retry; without one, a retry may create a duplicate link
- consistency: read-after-write; the new code is warmed in cache before the call returns
- supports: FR1

**GET /{code}** — Redirect to the original URL.

- response: `302 Location: long_url; 404 unknown code`
- auth: none
- error_semantics: unknown codes are negative-cached briefly to absorb scans
- consistency: read-after-write for newly created codes; hot keys are served from cache
- supports: FR2

**GET /links/{code}/stats** — Return click totals.

- response: `200 {total, daily: [{day, count}]}; 404 unknown code`
- auth: none in V1 because ownership is not authenticated
- pagination: none in V1; the daily window is the last 90 days
- supports: FR3

### Data flow

| Step ID | Description |
| --- | --- |
| DF1 | Create validates the URL, generates a random 7-character base62 code, inserts under the unique constraint with bounded retry, warms the cache, and returns the short URL. |
| DF2 | Redirect reads the edge cache, then the Redis cache, then the link store; it emits a click event asynchronously and returns 302. |
| DF3 | The aggregator consumes click events, upserts click_daily, and serves stats from the analytics store. |

## Phase 3 — Architecture

Nodes:

| id | role | custom_role_name | label | technology | subtitle | icon_key | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| browser | client | | Browser | — | — | — | — |
| edge_cache | cdn | | Edge Cache | CloudFront | Caches 302s for hot codes | | Serves hot links without reaching the origin and uses short TTLs |
| link_api | service | | Link API | FastAPI | Stateless and autoscaled | | Owns create, redirect, and stats reads |
| redirect_cache | cache | | Redirect Cache | Redis Cluster | Cache-aside lookup for code to URL | | Single-flight on miss and replicated hot keys prevent one-key saturation |
| link_store | database | | Link Store | Postgres | Partitioned by month with read replicas | | The unique constraint on code is the correctness backstop |
| click_events | event_broker | | Click Events | Kafka | Durable and partitioned by code | | Decouples analytics from the redirect path |
| aggregator | worker | | Aggregator | — | Consumes click events | | Idempotent upserts and a lag monitor against 5 minutes |
| analytics_store | database | | Analytics Store | Postgres | Separate from the link store | | Isolates analytics growth from redirects |

Edges:

| id | source → target | label | protocol | custom_protocol_name | interaction_pattern | custom_interaction_name | purpose | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| e_create | browser → link_api | Create / stats | http_rest | | synchronous | | Client creates links and reads stats | |
| e_redirect | browser → edge_cache | Redirect | http_rest | | synchronous | | Redirect request hits the edge first | |
| e_edge_origin | edge_cache → link_api | Cache miss | http_rest | | synchronous | | Edge forwards misses to the origin | |
| e_cache | link_api → redirect_cache | Lookup code | redis | | synchronous | | Cache-aside lookup with single-flight | |
| e_db_read | link_api → link_store | Read on miss / write link | sql | | synchronous | | Unique insert and fallback read | |
| e_emit | link_api → click_events | Emit click | kafka | | asynchronous | | Redirect returns without waiting for analytics | |
| e_consume | click_events → aggregator | Consume click | kafka | | asynchronous | | Aggregator builds daily counts | |
| e_upsert | aggregator → analytics_store | Upsert daily counts | sql | | asynchronous | | Bounded-lag rollups | |
| e_stats | link_api → analytics_store | Read stats | sql | | synchronous | | Stats reads never touch the redirect store | |

## Deep Dive transcript

### Probe 1 — Hot-link cache stampede

- concern_id: hot_link_read_concentration
- topic: Hot/viral short URLs
- category: Traffic concentration & caching
- stress_scenario_id: SS_HOT_LINK
- references: graph_node:redirect_cache; graph_node:link_store; graph_node:edge_cache
- status: completed

> **INTERVIEWER:** Suppose one code jumps to 5,000 redirects/s. Walk me through what happens at the edge, the Redis cache, and the link store, and where this design could still fall over.
>
> **CANDIDATE:** The edge picks up most of the traffic because the 302 is cacheable with a short TTL, so repeated redirects for the hot code never reach us. On an edge miss, the Link API does a cache-aside lookup. If the key is absent, single-flight lets exactly one request load from the link store and populates Redis while the others wait, so we do not stampede the primary. I also replicate the hot key into a few Redis slots and rely on the edge for the worst concentration, which keeps a single shard from becoming the bottleneck.
>
> **INTERVIEWER:** What if Redis loses that key during the spike?
>
> **CANDIDATE:** The edge still serves cached 302s for most requests. For the requests that reach origin, single-flight collapses concurrent misses to one link-store read, and the primary read plus replicas can absorb a few thousand reads per second. If the whole cache tier is lost, request collapsing keeps the load proportional to distinct codes rather than total requests, and the replicas give us headroom to recover. The remaining risk is a cold cache combined with a code that is not at the edge, which is why I keep the negative cache and a warm-on-write path.

### Probe 2 — Click surge and lag

- concern_id: analytics_off_critical_path
- topic: Analytics isolation
- category: Analytics & reliability
- stress_scenario_id: SS_CLICK_SURGE
- references: graph_edge:e_emit; graph_edge:e_consume; graph_node:analytics_store
- status: completed

> **INTERVIEWER:** Click events rise to 50,000/s. How do you keep redirects fast and statistics within five minutes?
>
> **CANDIDATE:** The redirect handler only appends the event to the Kafka producer's in-memory buffer and returns; it never waits for a broker acknowledgment on the request path. The producer is bounded: when the buffer fills, we drop analytics events instead of slowing redirects, and we alert on the drop and lag metrics. The aggregator consumes in parallel partitions, does idempotent upserts keyed by code and day, and writes to the separate analytics store. At 50,000/s with batch aggregation, the five-minute lag is a throughput and consumer-count question, not a redirect question.
>
> **INTERVIEWER:** Duplicates are possible with that producer. Does that break stats?
>
> **CANDIDATE:** It can over-count by a small amount. I use an event ID and an idempotent upsert where I can, and where I cannot deduplicate exactly I accept slight over-counting because click semantics are deliberately unspecified. The alternative, an exactly-once pipeline, would add coupling and latency for a number the problem does not define precisely.

### Probe 3 — Code generation under a creation surge

- concern_id: key_generation_collision
- topic: Key generation and collisions
- category: Key generation & uniqueness
- stress_scenario_id: SS_LINK_CREATION_SURGE
- references: graph_node:link_store; entity:link:fields[0]; estimate:E3
- status: completed

> **INTERVIEWER:** New-link creation jumps to 100,000,000/day. How do you keep codes unique and the write path healthy?
>
> **CANDIDATE:** I generate a random 7-character base62 code and insert it under the unique constraint on code. A collision returns a duplicate-key error, and I retry with a bounded number of attempts; at 62^7, about 3.5 trillion codes, collisions stay rare even at the surge rate, and the store constraint is the real guarantee. If retries spike, I can add a short random prefix or move to an allocator that hands out counter blocks, but I would keep the unique constraint as the backstop.
>
> **INTERVIEWER:** What happens to storage at that rate?
>
> **CANDIDATE:** At 100 bytes per link the surge adds about 10 GB/day, or roughly 3.65 TB/year, so the monthly partition is essential and I would add hash sub-partitioning once a month gets too large. I would also archive cold partitions to object storage rather than deleting them, because links do not expire.
