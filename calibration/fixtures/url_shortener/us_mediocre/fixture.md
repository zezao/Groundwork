# Calibration fixture — us_mediocre

> Class: **mediocre**. A plausible URL Shortener submission with real gaps and
> Deep Dives skipped, so coverage disclosure is exercised.

## Problem prompt

Design a service that turns long URLs into short links and redirects visitors from
the short link to the original URL. Users should be able to see basic usage
statistics for their links.

## Phase 1 — Problem & scoping

### Functional requirements

| ID | Priority | Requirement |
| --- | --- | --- |
| FR1 | P0 | A user can paste a long URL and receive a short link. |
| FR2 | P0 | A visitor who opens a short link is redirected to the original URL. |
| FR3 | P2 | A user can see the total number of clicks for a short link. |

### Non-functional requirements

| ID | Requirement | Metric | Threshold | Unit | Scope |
| --- | --- | --- | --- | --- | --- |
| NFR1 | The redirect should respond in under 100 ms at p99. | p99 latency | 100 | ms | redirect |
| NFR2 | The redirect service should stay highly available. | — | — | — | redirect |
| NFR3 | Click statistics should update quickly without slowing redirects down. | — | — | — | analytics |

### Assumptions

| ID | Assumption |
| --- | --- |
| A1 | Short codes are 7 characters from letters and digits. |
| A2 | Links do not expire and custom aliases are out of scope. |
| A3 | A click is a redirect. Repeated visits and bots both count. |
| A4 | Link creation is not rate-limited in V1. |

### Capacity estimates

| ID | Estimate | Calculation | Implication |
| --- | --- | --- | --- |
| E1 | 100,000,000 redirects/day is about 1,160 req/s average. | 100000000 / 86400 is about 1160 | A modest service should handle the average traffic. |
| E2 | 1,000,000 new links/day is about 12 writes/s. | 1000000 / 86400 is about 12 | Writes are much less frequent than reads. |

## Phase 2 — Core entities & API

### Entities

**link**
- id: link
- purpose: Stores a short code and the URL it points at.
- code (string, 7 chars, primary key, unique)
- long_url (string)
- created_at (timestamp)
- key: (code)

**click_daily**
- id: click_daily
- purpose: Counts clicks per code per day.
- code (string)
- day (date)
- count (integer)
- key: (code, day)

### API operations

**POST /links** — Create a short link.

- request: `{long_url}`
- response: `201 {code, short_url}`
- auth: none
- idempotency: not specified
- supports: FR1

**GET /{code}** — Redirect to the original URL.

- request: `{code}`
- response: `302 Location: long_url; 404 unknown code`
- auth: none

**GET /links/{code}/stats** — Return click totals.

- response: `200 {total, daily: [{day, count}]}`
- auth: none
- supports: FR3

## Phase 3 — Architecture

Nodes:

| id | role | custom_role_name | label | technology | subtitle | icon_key | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| browser | client | | Browser | — | — | — | — |
| link_api | service | | Link API | FastAPI | One service handles all requests | | |
| redirect_cache | cache | | Redirect Cache | Redis | Caches code lookups | | |
| link_store | database | | Link Store | Postgres | Stores links and daily click counts | | |
| click_events | message_queue | | Click Events | Kafka | Buffers click events | | |
| aggregator | worker | | Aggregator | — | Counts clicks | | |

Edges:

| id | source → target | label | protocol | custom_protocol_name | interaction_pattern | custom_interaction_name | purpose | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| e_create | browser → link_api | Create / stats | http_rest | | synchronous | | Client creates links and reads stats | |
| e_redirect | browser → link_api | Redirect | http_rest | | synchronous | | Client requests a redirect | |
| e_cache | link_api → redirect_cache | Lookup code | redis | | synchronous | | Cache-aside lookup | |
| e_db | link_api → link_store | Read / write | sql | | synchronous | | Link reads and writes | |
| e_emit | link_api → click_events | Emit click | kafka | | asynchronous | | Send each click to the queue | |
| e_consume | click_events → aggregator | Consume click | kafka | | asynchronous | | Aggregator reads events | |
| e_incr | aggregator → link_store | Increment counts | sql | | asynchronous | | Update daily counts | |
