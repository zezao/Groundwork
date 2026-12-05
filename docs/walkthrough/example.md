# Example submission — URL Shortener

> Walkthrough material for `docs/walkthrough/`. Not a calibration fixture.
> The gaps are deliberate. Read once as a reader before moving to `walkthrough.md`.

## Problem prompt

Design a service that turns long URLs into short links and redirects visitors from
the short link to the original URL. Users should be able to see basic usage
statistics for their links.

## Phase 1 — Problem & scoping

### Functional requirements

| ID | Priority | Requirement |
|---|---|---|
| FR1 | P0 | A user can paste a long URL and receive a short link. |
| FR2 | P0 | A visitor who opens a short link is redirected to the original URL. |
| FR3 | P1 | A user can see the total number of clicks for a short link. |

### Non-functional requirements

| ID | Requirement |
|---|---|
| NFR1 | p99 redirect latency < 100 ms. |
| NFR2 | Redirect availability 99.99%. |
| NFR3 | Click statistics may lag by up to 5 minutes and must not add latency to redirects. |

### Assumptions

| ID | Assumption |
|---|---|
| A1 | Short codes are 7 characters from [a-zA-Z0-9]. |
| A2 | Links do not expire. |
| A3 | Custom aliases are out of scope. |

### Capacity estimates

| ID | Estimate |
|---|---|
| E1 | 100M redirects/day is about 1,160 req/s average; assume 5x peak, about 5,800 req/s. |
| E2 | 1M new links/day is about 12 writes/s average. |
| E3 | About 37 GB of link records per year at ~100 bytes each. |

## Phase 2 — Core entities & API

### Entities

**link**
- code (string, 7 chars, primary key, unique)
- long_url (string)
- created_at (timestamp)
- owner_id (string, nullable)

**click_daily**
- code (string)
- day (date)
- count (integer)
- key: (code, day)

### API operations

**POST /links** — create a short link.
- request: `{long_url}`
- response: `201 {code, short_url}`
- auth: none
- idempotency: not specified
- supports: FR1

**GET /{code}** — redirect to the original URL.
- response: `302 Location: long_url; 404 unknown code`
- consistency: read-after-write

**GET /links/{code}/stats** — return click totals.
- response: `200 {total, daily: [{day, count}]}`
- supports: FR3

## Phase 3 — Architecture

Nodes:

| id | role | label | technology | subtitle | annotations |
|---|---|---|---|---|---|
| browser | client | Browser | — | — | — |
| link_api | service | Link API | FastAPI | — | — |
| redirect_cache | cache | Redirect Cache | Redis | — | — |
| link_store | database | Link Store | Postgres | — | — |
| click_events | message_queue | Click Events | Kafka | — | — |
| aggregator | worker | Aggregator | — | — | — |

Edges:

| id | source → target | label | protocol | interaction_pattern | purpose |
|---|---|---|---|---|---|
| e_create | browser → link_api | Create / stats | http_rest | synchronous | — |
| e_redirect | browser → link_api | Redirect | http_rest | synchronous | — |
| e_cache | link_api → redirect_cache | Lookup code | redis | synchronous | — |
| e_db | link_api → link_store | Read on miss / write | sql | synchronous | — |
| e_emit | link_api → click_events | Emit click | kafka | asynchronous | — |
| e_consume | click_events → aggregator | Consume click | kafka | asynchronous | — |
| e_incr | aggregator → link_store | Increment counts | sql | asynchronous | — |

## Deliberate gaps (for the reader)

Not present in this submission, and expected to be surfaced by the reviewer or the
scorecard:

- no CDN in front of redirects;
- no hot-key handling or request coalescing for a single code;
- `POST /links` has no idempotency mechanism;
- "click" is never defined, so FR3 and NFR3 are under-specified;
- no rate limit on public link creation;
- no partitioning or growth note for `link` or `click_daily`;
- `GET /{code}` records no `supports` link, so no operation is listed as supporting FR2. An expected `requirements.unlinked_api` static finding, even though the redirect is plainly present: the finding is about the recorded link, not about coverage.
