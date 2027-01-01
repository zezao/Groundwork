# Calibration fixture — rl_strong

> Class: **strong**. A well-reasoned Rate Limiter submission with atomic
> per-key counters, cached plan rules, bounded failure fallback, hot-key
> isolation, and completed Deep Dives. Agent-authored and not board-reviewed.

## Problem prompt

Design a rate limiter that protects a public API by restricting how many requests each API key can make. It should work across many API servers, tell clients when they have exceeded their limit, and let operators change plan limits without redeploying the API.

## Phase 1 — Problem & scoping

### Functional requirements

| ID | Priority | Requirement |
| --- | --- | --- |
| FR1 | P0 | Each API key's requests are admitted or rejected according to the sustained limit and burst capacity of its plan across many API servers. |
| FR2 | P0 | A rejected request receives HTTP 429 with retry information telling the client when it may retry. |
| FR3 | P1 | An authorized operator can change a plan's limit and the change takes effect across API servers within 60 seconds without redeploying the API. |

### Non-functional requirements

| ID | Requirement | Metric | Threshold | Unit | Scope |
| --- | --- | --- | --- | --- | --- |
| NFR1 | The limit check adds at most 5 ms to a request at p99. | p99 added latency | 5 | ms | request path |
| NFR2 | The protected API targets 99.99% availability, and a limiter outage must not make it unavailable. | availability | 99.99 | percent | protected API |
| NFR3 | In normal operation a key is admitted at most 5% above its limit; looser enforcement is acceptable while limiter components are unavailable. | over-admission | 5 | percent | normal operation |
| NFR4 | The service supports 100,000 requests/s across all keys, including a 1,000 requests/s busiest key, with up to 1,000,000 active keys/day on 200 API instances. | requests | 100000 | req/s | total traffic |
| NFR5 | A changed plan limit takes effect within 60 seconds. | propagation | 60 | s | plan changes |

### Assumptions

| ID | Assumption |
| --- | --- |
| A1 | Counting window behavior is unspecified, so each key uses a token bucket with the plan's sustained refill rate and burst capacity; no fixed shared window is assumed. |
| A2 | Multi-region behavior is unspecified; the service runs in one region across three availability zones and limits are enforced within that region. |
| A3 | Anonymous traffic limits, per-endpoint or per-organisation dimensions, weighted request costs, service-wide overload protection, remaining-allowance headers, and usage reporting are out of scope. |
| A4 | The existing authentication layer supplies an authenticated API key on every request; only authorized operators can change plan limits. |
| A5 | The limiter is on the request path, but it fails open under a conservative per-instance local limit during a counter-tier outage so the protected API stays available, accepting looser enforcement while components are unavailable. |

### Capacity estimates

| ID | Estimate | Calculation | Implication |
| --- | --- | --- | --- |
| E1 | 100,000 decisions/s across 200 API instances is about 500 decisions/s per instance; the surge scenario is 1,000,000 decisions/s. | 100000 / 200 = 500; stress is 10x baseline | Partition counters by API key and keep the check to one round trip. |
| E2 | 1,000,000 active API keys at about 100 bytes of counter state each is about 100 MB. | 1000000 x 100 bytes = 100 MB | Counter state fits in a partitioned in-memory tier and idle counters expire with TTLs. |
| E3 | The 5 ms p99 latency budget permits about one in-region atomic counter round trip per request, not several serial lookups. | 5 ms budget / one round trip = feasible; each extra hop is a large share | Cache plan rules locally and combine refill plus consume in one atomic store operation. |
| E4 | The busiest key at 1,000 requests/s hits one counter shard, and the abusive-key scenario is 50,000 requests/s on that one key. | 50000 / 1000 = 50x baseline | Partitioning helps total throughput but cannot split one key, so reject over-limit traffic cheaply and locally. |

### Clarifications

| ID | Question | Answer | Supporting fact IDs |
| --- | --- | --- | --- |
| C1 | How are requests counted over time? | That is not specified by the problem; you may state an assumption and defend it. | |
| C2 | Are limits enforced across multiple regions? | That is not specified by the problem; you may state an assumption and defend it. | |
| C3 | What is the default sustained limit and burst? | The default plan allows a sustained 10 requests per second per API key and accepts short bursts of up to 20 requests. | F_DEFAULT_LIMIT F_BURST |
| C4 | How quickly must a plan change take effect? | A changed limit must take effect within 60 seconds. | F_PROPAGATION |
| C5 | Should accepted responses include remaining-allowance headers? | That is not specified by the problem; you may state an assumption and defend it. | |

## Phase 2 — Core entities & API

### Entities

**plan**
- id: plan
- purpose: Durable plan definition with its sustained rate and burst capacity.
- plan_name (string, primary key, unique, not null)
- sustained_rate (integer, not null)
- burst_capacity (integer, not null)
- version (integer, not null)
- updated_at (timestamp, not null)
- key: (plan_name)
- lifecycle: Updated only through the authorized admin operation; version increments on change and cached rules refresh within 60 seconds.

**api_key**
- id: api_key
- purpose: Maps an authenticated API key to its current plan.
- key_id (string, primary key, unique, not null)
- plan_name (string, not null)
- key: (key_id)
- relationship: plan, many-to-one, each API key belongs to one plan
- lifecycle: Present in authenticated requests; mapping is cached with plan rules and refreshed within the propagation bound.

**rate_counter**
- id: rate_counter
- purpose: Per-key token bucket state maintained in the partitioned counter store.
- key_id (string, primary key, unique, not null)
- token_balance (decimal, not null)
- last_refill_at (timestamp, not null)
- expires_at (timestamp, not null)
- key: (key_id)
- relationship: api_key, one-to-one, one active bucket per API key
- lifecycle: Refilled and consumed atomically using the counter store clock; idle keys expire by TTL; a plan change clamps the balance to the new burst capacity.

### API operations

**POST /v1/requests/{endpoint}** — Serve a protected API request through the limiter check.

- id: api_check_request
- request: `{api_key from auth context, endpoint, request_body}`
- response: `2xx protected response when admitted; 429 {error, retry_after_seconds} when over limit`
- auth: existing authentication layer supplies the authenticated API key
- idempotency: admitted requests follow endpoint semantics; a rejected request performs no protected work and may be retried after retry_after_seconds
- error_semantics: returns 429 with a retry time when over limit; a counter-store timeout uses the conservative local fallback rather than failing the request, with looser enforcement
- consistency: atomic refill and consume per API key; normal operation over-admits at most 5 percent, while fallback may be looser during an outage
- supports: FR1, FR2

**PUT /admin/plans/{plan_name}** — Change a plan's sustained limit and burst.

- id: api_update_plan
- request: `{sustained_rate, burst_capacity}`
- response: `200 {plan_name, sustained_rate, burst_capacity, version}; 403 unauthorized; 422 invalid limit`
- auth: authorized operator only; API-key clients cannot change plan limits
- idempotency: repeated identical updates keep the requested values and return the current version
- error_semantics: 403 for non-operators; 422 for invalid rates or burst capacity
- consistency: durable write; versioned rules propagate to all limiters within 60 seconds and existing counters reconcile to the new burst capacity
- supports: FR3

### Data flow

| Step ID | Description |
| --- | --- |
| DF1 | The limiter middleware authenticates the API key from request context, resolves the cached plan rule, and performs an atomic refill-and-consume on the key's counter in the partitioned store. |
| DF2 | If the counter has a token, the middleware admits the request to the protected handler; otherwise it returns 429 with a retry time derived from the bucket's refill state. |
| DF3 | If the counter store times out, a short circuit breaker routes checks to a conservative per-instance local limit so the protected API stays available, then re-seeds counters conservatively after recovery. |
| DF4 | An authorized operator updates a plan in the durable store; the new version is published to caches and limiters refresh within 60 seconds, reconciling existing buckets to the new rule. |

## Phase 3 — Architecture

Nodes:

| id | role | custom_role_name | label | technology | subtitle | icon_key | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| api_client | client | | API Client | Existing client application | Calls the public API with an API key | — | Backs off and respects the 429 retry time |
| rate_limiter | rate_limiter | | Limiter Middleware | In-process per API instance | Runs before protected API work on 200 instances | — | Runs before expensive protected work and caches plan rules; Adds at most one in-region counter round trip; On counter timeout uses a conservative local per-instance fallback so the API stays available with looser enforcement |
| protected_api | service | | Protected API | FastAPI handlers | Executes admitted business work | — | Only requests admitted by the limiter reach protected handlers |
| counter_store | cache | | Counter Store | Redis Cluster | Partitioned per-key token buckets | — | Partitions counters by API key and expires idle keys with TTL; Refills and consumes each key atomically using the store clock; A hot key remains one shard and cannot be split by partitioning |
| plan_store | database | | Plan Store | Postgres | Durable plans and API-key mappings | — | Durable authorized plan updates with versions; Limits protect API capacity and are not used for billing |
| rule_cache | cache | | Rule Cache | Redis cache and pub/sub | Versioned rules near limiters | — | Keeps plan rules and key mappings cached and refreshes within 60 seconds; Keeps last known rules if the plan source is unavailable |
| admin_service | service | | Admin API | FastAPI | Authorized plan management | — | Only authorized operators can change plan limits; Writes the durable plan then publishes the new rule version |
| operator | client | | Operator | Authorized staff console | Changes plan limits | — | Authorized administrator |

Edges:

| id | source → target | label | protocol | custom_protocol_name | interaction_pattern | custom_interaction_name | purpose | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| e_request | api_client → rate_limiter | API request | http_rest | | synchronous | | Every request passes the limiter check before protected work | |
| e_admit | rate_limiter → protected_api | Admitted request | http_rest | | synchronous | | Forward only requests admitted by the check | |
| e_consume | rate_limiter → counter_store | Atomic refill and consume | redis | | synchronous | | One atomic check and update per API key | |
| e_rule_read | rate_limiter → rule_cache | Read cached rule | redis | | synchronous | | Resolve key plan and limit without a database lookup per request | |
| e_rule_push | rule_cache → rate_limiter | Push rule version | redis | | asynchronous | | Propagate changed plan rules to limiters | Change reaches limiters within the 60-second propagation bound |
| e_rule_refresh | rate_limiter → plan_store | Refresh rules | sql | | synchronous | | Poll durable rules when notification misses or cache is cold | |
| e_admin | operator → admin_service | Change plan | http_rest | | synchronous | | Authorized limit management request | |
| e_plan_write | admin_service → plan_store | Durable plan update | sql | | synchronous | | Write versioned plan and key mapping changes | |
| e_rule_publish | admin_service → rule_cache | Publish rule version | redis | | asynchronous | | Publish the new plan version after durable commit | |

## Deep Dive transcript

### Probe 1 — Simultaneous last-token race

- concern_id: distributed_accuracy
- topic: Enforcement across API instances
- category: Enforcement across instances
- stress_scenario_id: SS_TRAFFIC_SURGE
- references: graph_edge:e_consume; graph_node:counter_store; entity:rate_counter:lifecycle_notes
- status: completed

> **INTERVIEWER:** At the 1,000,000 requests/s surge, two API instances see the last token in one key's bucket at the same time. How do you ensure only one request is admitted, and what if you use local token leases instead?
>
> **CANDIDATE:** The shared counter store uses one atomic refill-and-consume operation per key using the store's clock, so the check and decrement are indivisible. Both instances send their update to the same key partition; the store returns success to exactly one when the bucket has one token, and the other gets rejected with a retry time computed from the refill rate. I do not do a read followed by a separate write because that race is exactly how a design over-admits. For the 5% accuracy target, a shared atomic counter is the clean path. If I used local token leases to cut round trips, I would have to bound the leftover tokens across all instances; with 200 instances even one token of slack per instance can blow past 5% on a small plan, so leases only work when the leased batch and instance count keep the worst-case over-admission inside the bound.
>
> **INTERVIEWER:** How does partitioning the counter store affect that guarantee?
>
> **CANDIDATE:** Partitioning by API key spreads total load and gives each key one authority, so the atomicity is per key and hot shards are isolated from the rest of the traffic. It does not split one very busy key; that key still lands on one shard, which is why the next step is cheap local rejection when it is over limit rather than hoping more partitions help.

### Probe 2 — Slow counter store

- concern_id: limiter_outage
- topic: Limiter outage and degradation
- category: Limiter outage & degradation
- stress_scenario_id: SS_SLOW_COUNTERS
- references: graph_node:rate_limiter:annotations[2]; graph_node:counter_store; assumption:A5
- status: completed

> **INTERVIEWER:** The counter store becomes slow at 200 ms instead of failing outright. What happens to request latency and protection while it recovers?
>
> **CANDIDATE:** The limiter uses a short timeout and a circuit breaker so requests do not queue behind a slow dependency. When the store is unavailable or slow, I fail open under a conservative local limit per instance instead of rejecting all traffic; that keeps the API available under the 99.99% target. The local limit is a small share of the plan limit divided across the known instance count, and I emit a metric for the worst-case over-admission so the 5% guarantee is explicitly relaxed only while the component is unavailable. After recovery I re-seed counters conservatively rather than starting every bucket full, so recovery does not create a burst that wipes out the protection.
>
> **INTERVIEWER:** Why not queue requests until the store responds?
>
> **CANDIDATE:** Queueing would turn a slow limiter dependency into latency and pile-up for the protected API, which is the outage we most need to avoid. A bounded timeout plus fallback keeps the request path fast and states the trade-off: protection is temporarily looser while the API stays up.

### Probe 3 — Abusive hot key

- concern_id: counter_scaling_hot_keys
- topic: Counter throughput and hot keys
- category: Counter throughput & hot keys
- stress_scenario_id: SS_ABUSIVE_KEY
- references: graph_node:counter_store:annotations[2]; estimate:E4; graph_node:rate_limiter:annotations[0]
- status: completed

> **INTERVIEWER:** One API key floods the API at 50,000 requests/s. How do you keep that one key from taking down the counter tier or slowing other keys?
>
> **CANDIDATE:** Partitioning spreads normal load across counter shards, but this one key is one counter and cannot be split. The limiter can reject it locally once its cached rule shows it is far over its limit, using a short local deny window or retry time rather than sending every flood request to the counter store. That makes rejecting an abusive key cheap. If I lease token batches to instances to reduce store traffic, the batch size must keep the aggregate over-admission inside the 5% accuracy bound in normal operation. Idle counters expire by TTL so a rotating set of keys does not grow memory without bound, and other keys on other partitions continue normally.
>
> **INTERVIEWER:** Does adding more counter partitions help this key?
>
> **CANDIDATE:** No, because a per-key limit has to be decided against one authoritative bucket. More partitions help aggregate throughput and isolate other keys, but the abusive key's decision has to happen at the edge with local rejection or tightly bounded leases. That is why the capacity estimate treats the busiest key as a single-shard concentration rather than assuming partitions solve it.

