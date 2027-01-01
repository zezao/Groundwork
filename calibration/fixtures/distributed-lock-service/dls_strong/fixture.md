# Calibration fixture — dls_strong

> Class: **strong**. A well-reasoned Distributed Lock Service submission with
> leased grants, fencing tokens enforced at protected resources, consensus
> failover, availability/safety trade-offs, and completed Deep Dives.
> Agent-authored and not board-reviewed.

## Problem prompt

Design a distributed lock service that lets many backend services coordinate exclusive access to shared resources. Clients can acquire, renew, and release locks, and a lock held by a failed client eventually becomes available to others. The service should keep working when machines and networks fail.

## Phase 1 — Problem & scoping

### Functional requirements

| ID | Priority | Requirement |
| --- | --- | --- |
| FR1 | P0 | A backend service can acquire exclusive ownership of a named lock and receives a grant id, lease duration, and fencing token, while an immediate attempt on a held lock returns not-acquired. |
| FR2 | P0 | The current holder can renew or release the lock using proof of ownership, and a lock whose lease expires becomes available to another client. |
| FR3 | P0 | A protected storage service atomically rejects any write whose fencing token is older than the highest token it has accepted for that lock name. |
| FR4 | P1 | A client can retry an acquire, renew, or release after a timeout without creating a second distinct grant. |

### Non-functional requirements

| ID | Requirement | Metric | Threshold | Unit | Scope |
| --- | --- | --- | --- | --- | --- |
| NFR1 | Uncontended acquire latency stays below 50 ms at p99 within the region. | p99 acquire latency | 50 | ms | uncontended acquire path |
| NFR2 | The lock service targets 99.99% availability within one region. | availability | 99.99 | percent | lock service |
| NFR3 | Safety takes precedence over availability: two clients must never both apply protected writes under one lock, so grants and renewals are refused without a quorum rather than failing open. | safety property | — | — | protected writes across partitions |
| NFR4 | The service supports 100,000 held locks while sustaining 2,000 acquire requests/s and 10,000 lease renewals/s. | active locks | 100000 | locks | lock state and throughput |
| NFR5 | An acknowledged grant or renewal remains held until released or its lease expires, including across coordinator failover. | durability | — | — | acknowledged grants |

### Assumptions

| ID | Assumption |
| --- | --- |
| A1 | Waiting and fairness are unspecified, so clients treat not-acquired as a signal to retry later with jittered backoff and there is no blocking waiter queue in this design. |
| A2 | Clock synchronization accuracy is unspecified, so the coordinator uses monotonic timers for expiry and clients measure their lease conservatively from when the request was sent. |
| A3 | Multi-region deployment is out of scope; the service runs in one region across three availability zones and refuses grants or renewals if it loses quorum. |
| A4 | Namespace isolation, quotas, administrative forced release, and audit history are unspecified and out of scope. |
| A5 | Protected storage services are owned by the same organisation and their write interface can be changed to require and check a fencing token. |
| A6 | Clients are internal backend services authenticated by the existing identity service. |

### Capacity estimates

| ID | Estimate | Calculation | Implication |
| --- | --- | --- | --- |
| E1 | 100,000 held locks at about 300 bytes each is about 30 MB of lock state. | 100000 x 300 bytes = 30 MB | The lock state fits in memory with a durable replicated log; write throughput matters more than memory. |
| E2 | Baseline write load is about 14,000 writes/s before batching: 10,000 renewals/s plus 2,000 acquires/s and about 2,000 releases/s. | 10000 + 2000 + 2000 = 14000 writes/s | Batch renewals per client session and partition lock names across consensus groups. |
| E3 | Renewing 100,000 active locks every 10 seconds produces about 10,000 renewals/s. | 100000 / 10 s = 10000 renewals/s | Renewal load dominates the write path and must be protected from an acquire surge. |
| E4 | A hot lock at 10,000 clients is 100x the 100-client baseline and cannot be split by partitioning its name. | 10000 / 100 = 100x | Shape contention at the edge with jitter or waiter notification rather than adding partitions for one name. |

### Clarifications

| ID | Question | Answer | Supporting fact IDs |
| --- | --- | --- | --- |
| C1 | How long is a lease by default? | The default lease duration is 30 seconds. | F_LEASE_DURATION |
| C2 | Can clients queue or wait for a held lock? | That is not specified by the problem; you may state an assumption and defend it. | |
| C3 | Are shared read/write or reentrant locks supported? | Locks are exclusive. Shared (read/write) locks and reentrant acquisition are out of scope. | F_EXCLUSIVE_ONLY |
| C4 | What should happen during a partition? | Protecting the guarded data matters most: two clients must never both be able to apply protected writes under the same lock, even if this means refusing requests during a failure. | F_SAFETY_PRIORITY |
| C5 | How accurately are machine clocks synchronized? | That is not specified by the problem; you may state an assumption and defend it. | |

## Phase 2 — Core entities & API

### Entities

**lock**
- id: lock
- purpose: Authoritative lease record for one lock name.
- lock_name (string, primary key, unique, not null)
- grant_id (uuid, unique, not null)
- owner_id (string, not null)
- lease_expires_at (timestamp, not null)
- fencing_token (bigint, unique, not null)
- request_id (string, unique, not null)
- key: (lock_name)
- key: (grant_id)
- key: (fencing_token)
- lifecycle: One record per lock name; acquire, renew, and release are conditional on the current grant; fencing_token strictly increases on every new grant and does not reset across failover.

**fencing_record**
- id: fencing_record
- purpose: Highest fencing token accepted at one protected resource for one lock name.
- resource_id (string, not null)
- lock_name (string, not null)
- highest_token (bigint, not null)
- key: (resource_id, lock_name)
- lifecycle: Stored at the protected resource and updated atomically with each protected write; a write carrying a token lower than highest_token is rejected.

### API operations

**POST /locks/{lock_name}/acquire** — Acquire an exclusive lease.

- id: api_acquire_lock
- request: `{owner_id, request_id}`
- response: `200 {grant_id, lease_seconds, fencing_token, expires_at}; 409 {outcome: not_acquired}; 503 {outcome: unavailable}`
- auth: authenticated backend service identity from the existing identity service
- idempotency: request_id is the client request key; a retry after a timeout returns the existing grant and never creates a second grant
- error_semantics: 409 when the lock is already held and unexpired; 503 when no majority quorum is available
- consistency: a grant is acknowledged only after majority commit and registration of its fencing token at the protected resource
- supports: FR1, FR4

**POST /locks/{lock_name}/renew** — Extend the current lease.

- id: api_renew_lock
- request: `{grant_id, request_id}`
- response: `200 {expires_at, lease_seconds, fencing_token}; 409 {outcome: expired or not_owner}; 503 {outcome: unavailable}`
- auth: authenticated owner service; proof of ownership is the current grant_id
- idempotency: a request_id retry returns the current lease while the grant is still held
- error_semantics: 409 for an expired or non-owner grant; 503 without a majority quorum
- consistency: renewal extends only the current grant and never revives an expired or superseded grant
- supports: FR2, FR4

**POST /locks/{lock_name}/release** — Release the current lease.

- id: api_release_lock
- request: `{grant_id, request_id}`
- response: `204 released; 409 {outcome: expired or not_owner}; 503 {outcome: unavailable}`
- auth: authenticated owner service; proof of ownership is the current grant_id
- idempotency: a request_id retry cannot release a newer grant
- error_semantics: 409 for an expired or non-owner grant; 503 without a majority quorum
- consistency: release is conditional on the current grant and commits through the same authority as acquire
- supports: FR2, FR4

**POST /objects/{object_id}** — Apply a protected write after the fencing check.

- id: api_protected_write
- request: `{lock_name, fencing_token, payload}`
- response: `200 {applied: true}; 409 {outcome: stale_token}`
- auth: authenticated backend service
- idempotency: the caller supplies a write request id; the fencing check and write are atomic
- error_semantics: 409 when fencing_token is older than the highest token accepted for this object and lock_name
- consistency: the protected resource stores the highest accepted token per lock name and applies the write in one atomic operation
- supports: FR3

### Data flow

| Step ID | Description |
| --- | --- |
| DF1 | Acquire checks the lock record atomically, commits a new grant and strictly greater fencing token through the majority quorum, registers that token at the protected resource, and only then acknowledges the grant. |
| DF2 | Renew and release load the current grant, require the matching grant_id, and commit the new expiry or free state through the same authority. |
| DF3 | A protected write arrives with its fencing token; the resource compares it with the highest accepted token for that lock name and applies the write atomically only if the token is not stale. |
| DF4 | On coordinator failover the new leader takes over committed grants and tokens, restarting lease timers conservatively; without a quorum the service refuses new grants and renewals. |

## Phase 3 — Architecture

Nodes:

| id | role | custom_role_name | label | technology | subtitle | icon_key | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| backend_client | client | | Backend Service | Existing internal service | Authenticated lock client | — | Measures its lease conservatively on a monotonic clock and stops protected work when renewal cannot be confirmed; Retries with request_id and jittered backoff |
| lock_api | service | | Lock API | FastAPI | Stateless lock lifecycle API | — | Publishes distinct held, not-owner, expired, and unavailable outcomes; Accepts request_id for safe retries |
| lock_coordinator | service | | Lock Coordinator | Consensus-replicated service | Single authority per lock name | — | Decides grants, renewals, releases, and expiry across three availability zones; Refuses grants and renewals without a majority quorum; Partitions lock names across consensus groups and batches renewals per client session |
| lock_store | database | | Lock Store | Replicated consensus log | Durable grant and token state | — | Commits a grant by majority before acknowledgement; Fencing tokens strictly increase per lock name and survive leader failover |
| protected_storage | service | | Protected Storage | Modified storage service | Guarded writes require a fencing token | — | Stores the highest accepted fencing token per lock name and checks it atomically with each write; Rejects a write carrying a token older than the highest accepted token for that lock name |
| identity | external_system | | Identity Service | Existing SSO | Authenticates backend services | — | Existing service identity is authoritative; account provisioning is out of scope |

Edges:

| id | source → target | label | protocol | custom_protocol_name | interaction_pattern | custom_interaction_name | purpose | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| e_acquire | backend_client → lock_api | Acquire / renew / release | http_rest | | synchronous | | Send lock lifecycle requests | |
| e_identity | lock_api → identity | Verify identity | http_rest | | synchronous | | Authenticate the backend service | |
| e_coordinate | lock_api → lock_coordinator | Conditional lifecycle operation | grpc | | synchronous | | Reach the single authority for the lock name | |
| e_commit | lock_coordinator → lock_store | Durable conditional write | sql | | synchronous | | Commit grants, renewals, releases, and tokens through the replicated log | Majority commit is required before a grant is acknowledged |
| e_fence | lock_coordinator → protected_storage | Register fencing token | grpc | | synchronous | | Make the new grant's token effective at the protected resource | The new grant's fencing token is registered before acquire is acknowledged |
| e_write | backend_client → protected_storage | Protected write | http_rest | | synchronous | | Apply guarded data writes with the grant's fencing_token | |

## Deep Dive transcript

### Probe 1 — Paused holder and fencing

- concern_id: stale_holder_fencing
- topic: Stale holders and fencing
- category: Stale holders & fencing
- stress_scenario_id: SS_LONG_PAUSE
- references: graph_edge:e_fence; graph_node:protected_storage; entity:fencing_record:fields[2]
- status: completed

> **INTERVIEWER:** A holder stalls for 300 seconds, well past its 30-second lease, and resumes believing it still holds the lock. Another client has already acquired the name. What stops the stale holder's write?
>
> **CANDIDATE:** The resume itself is not what keeps anyone safe; the lock service never relies on the paused client to check its own clock. When the new client acquires the name, the coordinator commits a strictly larger fencing token and registers that token at the protected storage before the acquire response is acknowledged. The resource stores the highest accepted token per lock name. The paused holder's write carries its old token, which is lower than the newly registered token, so the resource rejects it atomically with the write check even if the new holder has not written data yet. The token comes from the replicated log, so a leader failover cannot reissue an old value. The client still uses a conservative monotonic lease timer to stop work promptly, but that is an optimization, not the safety boundary.
>
> **INTERVIEWER:** What if the protected resource is unavailable when the token is registered?
>
> **CANDIDATE:** Then the acquire cannot be acknowledged as usable; the coordinator returns unavailable rather than granting a lock whose stale holder could still write. That is the right availability trade-off here because the safety requirement takes precedence.

### Probe 2 — Leader failover and quorum loss

- concern_id: coordinator_failover
- topic: Failover and quorum loss
- category: Coordinator failure, replication & consistency
- stress_scenario_id: SS_ACQUIRE_SURGE
- references: graph_node:lock_coordinator; graph_node:lock_store; graph_edge:e_commit
- status: completed

> **INTERVIEWER:** Acquire load surges to 20,000 requests/s and the coordinator leader fails between committing a grant and sending its response. What happens to that grant and to clients retrying?
>
> **CANDIDATE:** The grant is committed only after a majority of the replicated log has accepted it, so the new leader inherits every acknowledged grant and the fencing token sequence. A retry carries the same client request_id; if the grant committed before the failure, the replay returns the existing grant, and if it did not commit, the retry can acquire cleanly without creating a second grant. A deposed leader cannot commit new grants without a quorum, so two leaders cannot both grant the same name. During the surge I protect renewals from acquire pressure by partitioning lock names across consensus groups and batching renewals per client session; a single hot name still has one authority and cannot be split by adding partitions.
>
> **INTERVIEWER:** The service claims 99.99% availability, but what does a client see when the coordinator loses quorum?
>
> **CANDIDATE:** The minority side refuses new grants and renewals with an unavailable outcome rather than granting locally or failing open. Existing holders keep working only until their own conservatively measured lease expires, and the new leader restarts lease timers conservatively so no lock is expired early. This intentionally spends a little availability budget to keep the safety guarantee: two clients can never both apply protected writes under one lock.
>
> **INTERVIEWER:** Why not promote an asynchronous replica to keep grants available faster?
>
> **CANDIDATE:** Asynchronous replication can lose an acknowledged grant or reuse a fencing token after failover, which can let an old holder's write slip past a new grant. A synchronous majority commit is the simpler correctness boundary, and the quorum cost is the availability trade-off I accept.

### Probe 3 — Hot lock and renewal load

- concern_id: contention_scaling
- topic: Hot locks and renewal load
- category: Contention, throughput & partitioning
- stress_scenario_id: SS_HOT_LOCK
- references: estimate:E2; estimate:E4; graph_node:lock_coordinator
- status: completed

> **INTERVIEWER:** One lock has 10,000 clients contending for it while 100,000 locks are active and renewal load is about 10,000/s. How do you keep that one name from starving everything else?
>
> **CANDIDATE:** Renewals and acquires for different lock names are partitioned across consensus groups, and client sessions batch renewals so renewal load does not multiply per operation. But one hot lock name still has to live on one authoritative shard; partitioning cannot split it. I keep the rejection path cheap by returning not-acquired with retry guidance and making clients use exponential backoff with jitter, or a waiter notification service if the candidate assumption allows queuing. That keeps 10,000 contenders from turning into a retry storm against the authority, while other lock names on other shards stay unaffected.
>
> **INTERVIEWER:** Would adding more coordinator nodes make the hot lock faster?
>
> **CANDIDATE:** No, because a single name has one ordered authority; adding nodes adds quorum work rather than splitting the key. I would reduce write amplification with session batching and edge admission for the hot name, and keep the lock state small. That is why the capacity estimate says throughput, not memory, is the constraint.

