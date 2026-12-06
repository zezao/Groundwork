# Calibration fixture — us_broken

> Class: **broken**. A structurally valid submission whose requirements, API, and
> architecture contradict each other and the declared problem facts.

## Problem prompt

Design a service that turns long URLs into short links and redirects visitors from
the short link to the original URL. Users should be able to see basic usage
statistics for their links.

## Phase 1 — Problem & scoping

### Functional requirements

| ID | Priority | Requirement |
| --- | --- | --- |
| FR1 | P0 | A user can submit a long URL and receive a short code. |
| FR2 | P0 | A visitor can fetch the original URL for a short code. |

### Non-functional requirements

| ID | Requirement | Metric | Threshold | Unit | Scope |
| --- | --- | --- | --- | --- | --- |
| NFR1 | Redirect responses stay under 100 ms at p99. | p99 latency | 100 | ms | redirect |
| NFR2 | The service is available 99.99% of the time. | availability | 99.99 | percent | whole service |
| NFR3 | Click statistics are always exact, so the redirect request writes and counts a click synchronously and may add up to 200 ms. | analytics latency added | 200 | ms | redirect |

### Assumptions

| ID | Assumption |
| --- | --- |
| A1 | Codes do not need to be unique because each long URL is stored only once. |
| A2 | Links do not expire. |
| A3 | A click is every redirect request, including bots and repeats. |
| A4 | One Postgres primary is fast enough, so no cache or replicas are needed. |

### Capacity estimates

| ID | Estimate | Calculation | Implication |
| --- | --- | --- | --- |
| E1 | 100,000,000 redirects/day is about 1,160 req/s average. | 100000000 / 86400 is about 1160 | A single primary handles the average, so no cache is needed. |
| E2 | 1,000,000 new links/day at 100 bytes is about 37 GB/day. | 1000000 x 100 is about 37 GB/day | Storage is not a concern for this design. |

## Phase 2 — Core entities & API

### Entities

**link**
- id: link
- purpose: Stores a long URL and the code generated for it.
- long_url (string, primary key, unique)
- code (string, 7 chars)
- created_at (timestamp)
- key: (long_url)

**click**
- id: click
- purpose: Records each redirect so statistics are always current.
- long_url (string)
- clicked_at (timestamp)
- key: (long_url, clicked_at)

### API operations

**POST /links** — Create a short code.

- request: `{long_url}`
- response: `200 {code}`
- auth: none
- idempotency: none; a retry creates a new code each time
- supports: FR1

**GET /{code}** — Look up a link.

- request: `{code}`
- response: `200 {long_url, code}`
- auth: none
- supports: FR2

**GET /links/{code}/stats** — Return the live click count.

- response: `200 {total}`
- auth: none

## Phase 3 — Architecture

Nodes:

| id | role | custom_role_name | label | technology | subtitle | icon_key | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| browser | client | | Browser | — | — | — | — |
| link_api | service | | Link API | FastAPI | A single instance | | |
| link_store | database | | Link Store | Postgres | A single primary with no replicas | | Stores links |
| click_store | database | | Click Store | Postgres | The same instance as the link store | | Written synchronously inside the redirect request |

Edges:

| id | source → target | label | protocol | custom_protocol_name | interaction_pattern | custom_interaction_name | purpose | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| e_redirect | browser → link_api | Redirect | http_rest | | synchronous | | Client requests a redirect | |
| e_lookup | link_api → link_store | Read link | sql | | synchronous | | Look up the long URL | |
| e_click | link_api → click_store | Write click | sql | | synchronous | | Count the click before responding | |
| e_stats | link_api → click_store | Read count | sql | | synchronous | | Serve live statistics | |

## Deep Dive transcript

### Probe 1 — Hot link and the single primary

- concern_id: hot_link_read_concentration
- topic: Hot/viral short URLs
- category: Traffic concentration & caching
- stress_scenario_id: SS_HOT_LINK
- references: graph_node:link_store; graph_node:click_store; graph_edge:e_click
- status: completed

> **INTERVIEWER:** One code reaches 5,000 redirects/s, there is no cache, and every redirect also writes a click row synchronously. What happens to the single Postgres primary?
>
> **CANDIDATE:** The lookup is a primary-key lookup, so the primary should keep up. I do not think a cache is necessary because it would add complexity and a consistency problem. The click write is also cheap, so I would keep it in the request path.
>
> **INTERVIEWER:** Does that synchronous click write affect the 100 ms p99 target?
>
> **CANDIDATE:** It adds some time, but the product cares more about exact live statistics than about a strict latency budget, so I would keep the current design.
