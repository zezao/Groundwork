# Calibration fixture — tw_strong

> Class: **strong**. A well-reasoned Twitter Timeline submission with a hybrid
> fan-out strategy, bounded serve-time merges for very large audiences, a
> transactional outbox between writes and events, a cache-first read path with
> throttled rebuild, and completed Deep Dives. Agent-authored and not
> board-reviewed.

## Problem prompt

Design a Twitter-like service where users post short text tweets, follow other accounts, and read a home timeline of the newest tweets from everyone they follow. Reading the timeline should stay fast at scale, and posting should stay fast even for accounts with millions of followers.

## Phase 1 — Problem & scoping

### Functional requirements

| ID | Priority | Requirement |
| --- | --- | --- |
| FR1 | P0 | A signed-in user can post a text tweet of at most 280 characters and receive an acknowledgement only after the tweet is durably stored. |
| FR2 | P0 | A user can open their home timeline and read up to 100 recent tweets from the accounts they follow, strictly newest first, and page further back on request. |
| FR3 | P1 | A user can follow and unfollow accounts; a newly followed account's recent tweets appear in the home timeline, and an unfollowed account's tweets stop appearing. |

### Non-functional requirements

| ID | Requirement | Metric | Threshold | Unit | Scope |
| --- | --- | --- | --- | --- | --- |
| NFR1 | Home timeline reads complete within 200 ms at p99, excluding client rendering. | p99 read latency | 200 | ms | home timeline reads |
| NFR2 | Posting a tweet is acknowledged within 100 ms at p99, whatever the author's audience size. | p99 post acknowledgement | 100 | ms | post path |
| NFR3 | A posted tweet appears in a follower's home timeline within 10 seconds. | visibility lag | 10 | s | followers |
| NFR4 | The timeline read path targets 99.9 percent availability. | availability | 99.9 | percent | timeline read path |
| NFR5 | The service sustains 200000 home timeline reads/s and 10000 tweets/s at peak, including accounts with 10000000 followers. | peak reads | 200000 | timeline reads/s | whole service |

### Assumptions

| ID | Assumption |
| --- | --- |
| A1 | Retention is not specified, so tweets are retained indefinitely and per-user timeline state keeps a bounded hot window of about 800 entries per user, with older pages reconstructed on demand. |
| A2 | Multi-region behavior is not specified, so the service runs in one region across three availability zones. |
| A3 | Moderation and visibility rules are not specified, so every posted tweet of a followed account is eligible for the timeline with no filtering. |
| A4 | Backfill depth is not specified, so following an account backfills its most recent 100 tweets into the home timeline. |
| A5 | Paging behavior is not specified, so pages beyond the hot window are served by a bounded on-demand merge of the followed accounts' recent tweets rather than a precomputed full history. |
| A6 | Inactive-user timelines are not kept warm: a user returning after roughly 30 days of inactivity gets a rebuild on first open instead of a maintained window. |
| A7 | Fan-out capacity is not declared, so the fan-out tier is provisioned for 2000000 timeline inserts/s, twice the 1000000 inserts/s baseline peak, and the hybrid threshold is set at 100000 followers from that budget. |

### Capacity estimates

| ID | Estimate | Calculation | Implication |
| --- | --- | --- | --- |
| E1 | Peak posting of 10000 tweets/s with an average audience of 100 followers is about 1000000 timeline inserts/s, and the posting storm scenario is about 10000000 inserts/s. | 10000 x 100 = 1000000 inserts/s; 100000 x 100 = 10000000 inserts/s | Fan-out must be asynchronous, partitioned by follower, and batched, and the post acknowledgement must never wait for it. |
| E2 | One post from a 10000000-follower account is 10000000 inserts: ten times the baseline 1000000 inserts/s workload in one event and five seconds of the provisioned 2000000 inserts/s fan-out capacity. | 10000000 / 1000000 = 10x baseline; 10000000 / 2000000 = 5 s | Very-large-audience posts must not fan out on write; a 100000-follower threshold caps one post at 100000 inserts, 5 percent of one second of the provisioned capacity, and larger accounts merge at serve time. |
| E3 | 200000 reads/s returning 100 tweets each is 20000000 tweet deliveries/s, about 4 GB/s at 200 bytes per tweet; the read spike scenario is ten times that. | 200000 x 100 = 20000000 tweets/s; x 200 bytes = 4 GB/s | The first page must come from the timeline and tweet-object caches; assembling pages from storage per read cannot carry this volume. |
| E4 | A hot window of 800 entries at 16 bytes per entry for 100000000 daily active users is about 1.3 TB of timeline state. | 100000000 x 800 x 16 bytes = 1.28 TB | Keep the bounded window, not the full follow history, warm in a tier partitioned by owner id, and reconstruct anything beyond it from the tweet store. |
| E5 | Tweet storage at the peak rate of 10000 tweets/s is about 2 MB/s, roughly 170 GB per day and 63 TB per year if sustained. | 10000 x 200 bytes = 2 MB/s; x 86400 = 170 GB/day; x 365 = 63 TB/year | An append-only store partitioned by author id absorbs linear growth, and its clustered feed table serves backfill and merges directly. |

### Clarifications

| ID | Question | Answer | Supporting fact IDs |
| --- | --- | --- | --- |
| C1 | How many tweets does one timeline request return? | One home timeline request returns up to 100 recent tweets. | F_TIMELINE_PAGE |
| C2 | Is the timeline ranked or strictly newest first? | The home timeline is strictly reverse-chronological: the newest tweet comes first, and ranking is out of scope. | F_TIMELINE_ORDER |
| C3 | Can users edit or delete their tweets? | Tweets cannot be edited after posting, and deleting tweets is out of scope. | F_NO_EDIT |
| C4 | How long are tweets retained? | That is not specified by the problem; you may state an assumption and defend it. | |
| C5 | When I follow someone new, how far back do their tweets appear in my timeline? | That is not specified by the problem; you may state an assumption and defend it. | |

## Phase 2 — Core entities & API

### Entities

**user**
- id: user
- purpose: Profile projection of a signed-in user for rendering timelines.
- user_id (uuid, primary key, unique)
- handle (string, not null)
- display_name (string, not null)
- key: (user_id)
- lifecycle: Owned by the existing identity service; the timeline service keeps a read-only projection and never manages accounts.

**tweet**
- id: tweet
- purpose: One immutable text tweet.
- tweet_id (string, primary key, unique)
- author_id (uuid, foreign key, not null)
- text (string, not null)
- created_at (timestamp, not null)
- client_token (string, not null)
- key: (tweet_id)
- key: (author_id, client_token)
- key: (author_id, created_at, tweet_id)
- relationship: user, many-to-one, each tweet has one author
- lifecycle: Immutable after the durable append; never edited and never deleted; the server assigns a time-ordered tweet_id; the per-author client_token key makes retries idempotent; the tweet, its author-feed row clustered by (created_at, tweet_id), and an outbox row are written in one author-partition batch.

**follow**
- id: follow
- purpose: Directed follow relationship that decides home timeline membership.
- follower_id (uuid, foreign key, not null)
- followee_id (uuid, foreign key, not null)
- created_at (timestamp, not null)
- key: (follower_id, followee_id)
- relationship: user, many-to-one, the follower
- relationship: user, many-to-one, the followed account
- lifecycle: Inserted on follow and deleted on unfollow in the same transaction as an outbox row that publishes the follow change; read by follower on rebuilds and through the reverse index by followee for fan-out.

**timeline_entry**
- id: timeline_entry
- purpose: Precomputed home timeline state for one user within the hot window.
- owner_id (uuid, foreign key, not null)
- tweet_id (uuid, foreign key, not null)
- author_id (uuid, foreign key, not null)
- inserted_at (timestamp, not null)
- key: (owner_id, tweet_id)
- relationship: tweet, many-to-one, one entry per tweet in one timeline
- relationship: user, many-to-one, the timeline owner
- lifecycle: Appended by fan-out workers in batches, deduplicated by owner and tweet id, and rendered in (created_at, tweet_id) order; backfilled on follow; entries beyond the hot window are dropped and reconstructed from the tweet store; the whole timeline is rebuildable cache, never the source of truth.

### API operations

**POST /v1/tweets** — Post a text tweet.

- id: api_post_tweet
- request: `{client_token, text}`
- response: `201 {tweet_id, author_id, created_at}; 400 text missing or over 280 characters; 401 unauthenticated`
- auth: bearer token from the existing identity service
- idempotency: client_token is the per-author idempotency key; a retry from the same author returns the original 201 response and never creates a second tweet
- error_semantics: text over 280 characters returns 400; a duplicate client_token returns the original 201 response
- consistency: the acknowledgement is returned only after the tweet, its author-feed row, and an outbox row are durably written in one author-partition batch; the outbox relay publishes the post event at least once, so a committed tweet cannot lose its fan-out; followers see the tweet within the visibility bound
- supports: FR1

**GET /v1/home_timeline** — Read the home timeline.

- id: api_get_home_timeline
- request: `{cursor?}`
- response: `200 {tweets: [{tweet_id, author_id, text, created_at}], next_cursor}; 401 unauthenticated`
- auth: bearer token from the existing identity service
- pagination: cursor pagination over (created_at, tweet_id) with a default and maximum page of 100 tweets
- ordering: strictly newest first by (created_at, tweet_id); ties break deterministically by tweet_id in both the page and the cursor, including serve-time merged tweets from followed very-large-audience accounts
- consistency: served from the precomputed hot window and the cached follow-derived state; a cache miss triggers a bounded, throttled rebuild rather than an error, and the timeline may lag posting by up to the visibility bound
- supports: FR2

**POST /v1/follows** — Follow an account.

- id: api_follow_account
- request: `{followee_id}`
- response: `201 {follower_id, followee_id, created_at}; 404 unknown account; 409 already following`
- auth: bearer token from the existing identity service
- consistency: the follow edge and its outbox row commit in one transaction before the acknowledgement; the outbox relay triggers the asynchronous backfill of the followed account's recent tweets and the follower's cached follow state is invalidated
- supports: FR3

**DELETE /v1/follows/{followee_id}** — Unfollow an account.

- id: api_unfollow_account
- request: `{}`
- response: `204; 404 not currently following`
- auth: bearer token from the existing identity service
- consistency: the unfollow edge deletion and its outbox row commit in one transaction before the acknowledgement; the follower's cached follow state is invalidated so the account is masked on the next read, and precomputed entries are removed lazily
- supports: FR3

### Data flow

| Step ID | Description |
| --- | --- |
| DF1 | A post is authenticated, its text validated against the 280-character limit, and deduplicated by (author, client_token); the server assigns a time-ordered tweet_id, writes the tweet, its author-feed row, and an outbox row in one durable author-partition batch, and the acknowledgement returns after that batch; the outbox relay publishes the post event at least once and retries until the broker acknowledges. |
| DF2 | Fan-out workers consume each post event, read the author's audience size from the follow graph, insert the tweet id into every follower's precomputed timeline for normal authors, and append very-large-audience posts to the author's recent-tweet list for the serve-time merge instead. |
| DF3 | A timeline read fetches the cursor page from the precomputed timeline, reads the cached follow-derived state (followed very-large-audience accounts and unfollowed-author masks) from the timeline tier, merges at serve time in (created_at, tweet_id) order, multigets tweet bodies by id, and fills object-cache misses from the tweet store. |
| DF4 | A follow commits the edge and its outbox row in one transaction, invalidates the follower's cached follow state, and triggers an asynchronous backfill of the followed account's recent tweets into the follower's timeline; an unfollow invalidates that state so the author is masked on the next read and removes entries lazily. |
| DF5 | A cache miss rebuilds the first page through a throttled, coalesced rebuild queue: fetch the user's follows, take each followed account's most recent tweets, merge by (created_at, tweet_id), deduplicate by tweet id, cache the page, and serve it, or serve a partial page with a retry cursor when the rebuild cannot finish inside the budget. |

## Phase 3 — Architecture

Nodes:

| id | role | custom_role_name | label | technology | subtitle | icon_key | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| client | client | | Client | Web / mobile | Posting, following, and timeline reads | | Caches the last timeline page and refreshes on open; Pages with the returned cursor when the user scrolls |
| identity | external_system | | Identity Service | Existing SSO | Issues signed user tokens | | Account and profile management are out of scope |
| write_api | service | | Write API | FastAPI | Post and follow endpoints | | Acknowledges a post only after the tweet, author-feed row, and outbox row are durably written; Deduplicates retries by the client token scoped to the author; Writes post and follow outbox rows in the same transaction as the change |
| read_api | service | | Read API | FastAPI | Home timeline reads | | Serves the first page from the timeline tier without the graph store on the steady-state read path; Merges followed very-large-audience accounts at serve time in the same (created_at, tweet_id) order; Rebuilds a bounded first page through a throttled rebuild queue instead of erroring |
| tweet_store | database | | Tweet Store | Cassandra | Append-only, partitioned by author id | | Immutable tweet records of about 200 bytes each; Holds the by-id record, the author feed table clustered by (created_at, tweet_id), the per-author idempotency key, and an outbox table, written in one author-partition batch; The source of truth for every acknowledged tweet |
| graph_store | database | | Follow Graph Store | Postgres | Follow edges with a reverse index | | Forward index by follower id for rebuilds and follow-state cache misses; Reverse index by followee id gives an author's audience for fan-out; Follow changes commit with an outbox row in the same transaction |
| outbox_relay | worker | | Outbox Relay | Debezium CDC or polling worker | Publishes committed outbox rows | | Reads or captures the tweet and follow outbox rows; Publishes post and follow events at least once and retries until the broker acknowledges; Marks rows sent only after the broker acknowledges |
| fanout_queue | message_queue | | Post Event Log | Kafka | Partitioned by author id | | Post and follow events published at least once from committed outbox rows; Consumer lag is the visibility lag and is monitored against the bound |
| fanout_worker | worker | | Fan-out Workers | Go | Consumer pool over post events | | Fans normal posts out into per-follower timelines partitioned by owner id; Skips fan-out for very-large-audience posts and leaves them to the serve-time merge; Batches inserts per timeline partition and refreshes cached follow state after backfill; Applies the 100000-follower hybrid threshold |
| timeline_store | cache | | Timeline Store | Redis Cluster | Precomputed home timelines, partitioned by owner id | | Hot window of about 800 tweet ids per user; Deduplicated by owner and tweet id; Entries beyond the window are dropped and reconstructed; Rebuildable cache, never the source of truth; Also caches each owner's follow-derived read state: followed very-large-audience accounts and unfollowed-author masks; Replicated per shard so node loss fails over instead of triggering a cold rebuild for every miss |
| recent_lists | cache | | Recent-Tweet Lists | Redis | Very-large-audience account lists | | Holds each very-large-audience account's recent tweets, shared across all of its readers; Updated by one append per post instead of fan-out to millions of followers; Read during serve-time merges alongside the precomputed timeline |
| tweet_cache | cache | | Tweet Object Cache | Redis | Tweet bodies keyed by tweet id | | Multiget serves a whole page of tweet bodies in one round trip; Filled from the tweet store on miss; Tweets are immutable so entries never go stale |

Edges:

| id | source → target | label | protocol | custom_protocol_name | interaction_pattern | custom_interaction_name | purpose | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| e_post | client → write_api | Post tweet | http_rest | | synchronous | | Create a durable tweet | Acknowledged only after the durable append |
| e_follow | client → write_api | Follow or unfollow | http_rest | | synchronous | | Change the follow graph | |
| e_auth_w | write_api → identity | Verify token | http_rest | | synchronous | | Authenticate the posting user | |
| e_append | write_api → tweet_store | Write tweet and outbox | custom | CQL | synchronous | | Write the tweet, author-feed row, and outbox row before acknowledgement | The 201 is returned only after this author-partition batch |
| e_follow_write | write_api → graph_store | Record follow edge | sql | | synchronous | | Commit the follow or unfollow and its outbox row in one transaction before acknowledgement | |
| e_outbox_tweets | outbox_relay → tweet_store | Read tweet outbox | custom | CQL | synchronous | | Read unsent post outbox rows or consume the change stream | |
| e_outbox_follows | outbox_relay → graph_store | Read follow outbox | sql | | synchronous | | Read unsent follow outbox rows or consume the change stream | |
| e_publish | outbox_relay → fanout_queue | Publish outbox events | kafka | | asynchronous | | Deliver post and follow events at least once from the outbox | The relay retries until the broker acknowledges and only then marks rows sent |
| e_follow_invalidate | write_api → timeline_store | Invalidate follow state | redis | | asynchronous | | Drop the owner's cached follow-derived read state after a follow change | The next read rebuilds the mask and large-account list once from the graph store |
| e_consume | fanout_queue → fanout_worker | Consume events | kafka | | asynchronous | | Drive timeline fan-out and backfill | Consumer lag is monitored against the visibility bound |
| e_audience | fanout_worker → graph_store | Fetch audience | sql | | synchronous | | Read the author's followers or audience size | The reverse index gives the followers and the size drives the 100000-follower hybrid threshold |
| e_insert | fanout_worker → timeline_store | Append timeline entries | redis | | asynchronous | | Insert the tweet id into each follower's hot window | Batched per owner partition and deduplicated by owner and tweet id |
| e_list_append | fanout_worker → recent_lists | Append to recent-tweet list | redis | | asynchronous | | Maintain the serve-time merge list for very-large-audience accounts | One append per post replaces millions of timeline inserts |
| e_backfill_fetch | fanout_worker → tweet_store | Fetch recent tweets for backfill | custom | CQL | synchronous | | A follow event reads the followed account's recent tweets to backfill the follower's timeline | Shares the author-and-time index with serve-time merges |
| e_read | client → read_api | Read home timeline | http_rest | | synchronous | | Fetch the newest page of the timeline | |
| e_auth_r | read_api → identity | Verify token | http_rest | | synchronous | | Authenticate the reading user | |
| e_timeline_read | read_api → timeline_store | Fetch timeline ids | redis | | synchronous | | One round trip for the page of tweet ids and the owner's cached follow-derived state | A miss takes the throttled rebuild path, not an error; Rebuilt pages are written back to the hot window |
| e_list_read | read_api → recent_lists | Read recent-tweet lists | redis | | synchronous | | Merge followed very-large-audience accounts' recent tweets at serve time | Uses the cached follow-derived list rather than querying the graph store |
| e_author_fetch | read_api → tweet_store | Fetch tweet records | custom | CQL | synchronous | | Serve-time merges and rebuilds fetch recent tweets by author; object-cache misses fetch by tweet id | Merged entries keep the (created_at, tweet_id) order and are deduplicated by tweet id |
| e_rebuild | read_api → graph_store | Fetch follows on miss | sql | | synchronous | | Read the user's followed accounts on a cache miss for rebuilds and follow-state metadata | Not on the steady-state read path: follow-derived state is cached in the timeline tier |
| e_multiget | read_api → tweet_cache | Multiget tweet bodies | redis | | synchronous | | Fetch the page's tweet records by id | Misses are filled from the tweet store and tweets are immutable so entries never go stale |

## Deep Dive transcript

### Probe 1 — One post, every user

- concern_id: celebrity_fanout
- topic: Celebrity posts & fan-out
- category: Celebrity accounts & hot posts
- stress_scenario_id: SS_CELEBRITY_BLAST
- references: graph_node:fanout_worker; graph_node:recent_lists; graph_edge:e_list_append; estimate:E2; graph_node:fanout_queue
- status: completed

> **INTERVIEWER:** An account followed by 100000000 users — every active user — posts one tweet. Walk me through what your system does, and what normal posts do meanwhile.
>
> **CANDIDATE:** The write path is unchanged in what the client sees: the write API writes the tweet, its author-feed row, and an outbox row in one durable batch and acknowledges within the post budget, and the outbox relay publishes the event, so the post cannot be lost between storage and queue. The post event carries the author id, and the fan-out worker reads the audience size from the graph store's reverse index and compares it with the 100000-follower hybrid threshold — set so one fanned-out post adds at most about 100000 inserts, 5 percent of one second of the provisioned 2000000 inserts/s fan-out budget. This author is far above it, so the worker performs no timeline inserts and instead appends the tweet to the author's recent-tweets list, which the read path merges at serve time. Normal posts keep consuming the queue and inserting into their followers' windows, so the celebrity post costs the pipeline one list append rather than 100000000 inserts. Estimate E2 frames the alternative: fanning this single post out on write is 10000000 inserts, ten times the baseline 1000000 inserts/s workload in one event and five seconds of the provisioned insert capacity, and every normal post would queue behind it.
>
> **INTERVIEWER:** What does the read path pay for that, and how do you keep the merged result ordered?
>
> **CANDIDATE:** On a read, the read API takes the precomputed page and merges the recent tweets of the very-large-audience accounts the user follows, fetched from each author's cached recent list; the list of followed large accounts comes from the user's cached follow-derived state in the timeline tier, so the graph store is not queried per read. The merge is a k-way merge by (created_at, tweet_id), and entries are deduplicated by tweet id, so a tweet that appears in both the precomputed window and the merge is shown once. Every path renders strictly by (created_at, tweet_id), so the merged page is indistinguishable in order from a fully precomputed one. The per-author recent lists are cached and shared by every reader of that author, so the marginal cost per read is a few cached list fetches rather than a storage query per author.

### Probe 2 — Posting storm and the visibility bound

- concern_id: fanout_pipeline_backpressure
- topic: Fan-out pipeline & lag
- category: Fan-out pipeline & lag
- stress_scenario_id: SS_POST_STORM
- references: graph_node:fanout_queue; graph_edge:e_consume; nfr:NFR3; graph_node:fanout_worker
- status: completed

> **INTERVIEWER:** Posting traffic jumps tenfold to 100000 tweets/s. What happens to your pipeline, and when does the 10-second visibility bound break?
>
> **CANDIDATE:** Posting acknowledgements are unaffected: the durable append scales on its own partitions and never waited for fan-out. Fan-out work grows tenfold to about 10000000 inserts/s at the average audience of 100, five times the provisioned 2000000 inserts/s fan-out capacity declared in A7, so consumer lag grows. Lag is the measurable form of the visibility bound: I monitor end-to-end event age per queue partition against the bound and scale workers on it. Workers are stateless and inserts are batched per timeline partition, so adding consumers raises insert throughput roughly linearly until the timeline tier's write ceiling. If lag still exceeds the bound, nothing is dropped: acknowledged tweets are durable, and the honest behavior is to keep serving slightly stale timelines, alert on the breach, and treat it as a freshness incident, because freshness is the requirement that yields first.
>
> **INTERVIEWER:** Your queue is partitioned by author. One prolific account posts thousands of tweets per second — what does that partition do?
>
> **CANDIDATE:** That author's events concentrate on one partition and one consumer, which is deliberate isolation: a hot author cannot slow anyone else's fan-out, and its lag is confined to its own followers. If that single partition's insert work still exceeds one consumer, I can shard the fan-out itself by re-publishing the audience lookup across follower-id shards so several workers share one author's inserts, trading one extra hop for parallelism. Either way the blast radius is that author's followers seeing lag, not the wider timeline population.

### Probe 3 — Cold timeline tier under a read spike

- concern_id: timeline_read_latency
- topic: Timeline reads & caching
- category: Timeline read path & caching
- stress_scenario_id: SS_READ_SPIKE
- references: graph_node:timeline_store; graph_edge:e_timeline_read; assumption:A6; estimate:E3
- status: completed

> **INTERVIEWER:** At 2000000 reads/s the timeline tier loses a third of its nodes. How do reads stay inside 200 ms p99 while partitions re-form and repopulate?
>
> **CANDIDATE:** Replica failover comes first: each timeline shard has a replica, so losing a third of the nodes promotes replicas and reads keep hitting them instead of rebuilding cold for every miss. Where data really is gone — a cold shard, or a returning inactive user's first open — misses enter a throttled rebuild queue with single-flight coalescing per owner. The arithmetic shows why synchronous rebuild per miss cannot be the default: a third of 2000000 reads/s would be about 670000 misses/s, and at roughly 100 followed accounts per rebuild that is tens of millions of author reads per second, far beyond the tweet store. So rebuild admission is capped to what the store can serve, rebuilds reuse cached per-author recent slices where present, and a read whose rebuild is still queued gets a partial first page with a retry cursor instead of paying the merge synchronously. Hit reads still stay within 200 ms; during the repair window a small share of reads get the degraded partial page, and I would report that honestly rather than claim every miss rebuilds for free. Timeline state is rebuildable cache, so losing nodes costs freshness, never an acknowledged tweet.
>
> **INTERVIEWER:** Why keep the precomputed tier at all — why not assemble every read from the tweet store and drop the timeline tier?
>
> **CANDIDATE:** Because reads dominate. At the baseline alone, 200000 reads/s each assembling from up to the accounts the user follows would multiply storage queries a hundredfold per read, and the spike scenario multiplies that again; E3 puts served volume at about 4 GB/s at baseline, which only a cache-first path sustains. Fan-out on write pays the per-follower cost once per tweet and turns almost every read into one timeline round trip plus one tweet-object multiget. Assembling on read would keep writes cheap and state small, but it spends the p99 budget on a merge for every user on every open, which is exactly the path that fails first under this scenario.
