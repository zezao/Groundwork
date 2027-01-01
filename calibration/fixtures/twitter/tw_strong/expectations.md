# Expectations — tw_strong

> Class: **strong**. Strong work may still have minor gaps; not every criterion
> must be pass. Agent-authored and not board-reviewed.

## Fixture

| field | value |
| --- | --- |
| fixture_id | tw_strong |
| class | strong |

## Criterion: scope.requirement_focus

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - requirement:FR1
  - requirement:FR2
  - requirement:FR3
- must_not_claim:
  - The requirements prescribe a specific timeline store, queue, or database technology.
  - Timeline reading or following is absent.
- rationale: Three prioritized user-visible capabilities cover posting with a durable acknowledgement, reading the newest-first timeline, and changing timeline membership by following.

## Criterion: scope.nfr_measurability

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - nfr:NFR1
  - nfr:NFR2
  - nfr:NFR3
  - nfr:NFR4
  - nfr:NFR5
- must_not_claim:
  - Read latency or visibility lag is unquantified.
  - The post acknowledgement is described as waiting for fan-out to finish.
- rationale: Read latency, post acknowledgement, visibility lag, availability, and peak read and post scale each record a metric, threshold, unit, and scope.

## Criterion: scope.assumptions_clarifications

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - assumption:A1
  - assumption:A2
  - assumption:A4
  - assumption:A6
  - assumption:A7
- must_not_claim:
  - An assumption treats retention, backfill depth, or region scope as a specified fact.
  - An assumption contradicts the strictly reverse-chronological order.
- rationale: Assumptions cover retention, region, backfill depth, paging, moderation, and inactive users, and grounded clarifications cite declared facts.

## Criterion: scope.capacity

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - estimate:E1
  - estimate:E2
  - estimate:E3
  - estimate:E4
- must_not_claim:
  - The fan-out amplification or celebrity-post arithmetic is off by an order of magnitude.
  - The read-volume estimate ignores the cache tier it justifies.
- rationale: Insert amplification, celebrity post cost, served read volume, timeline state, and storage growth are computed correctly and each drives a concrete design choice.

## Criterion: data.entities

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - entity:tweet:fields[0]
  - entity:follow:fields[0]
  - entity:timeline_entry:lifecycle_notes
- must_not_claim:
  - The tweet entity is mutable or deletable.
  - Timeline state has no owner key or no deduplication.
- rationale: Immutable tweets keyed by tweet id, follow pairs unique per follower and followee, and per-owner timeline state with deduplication, backfill, and rebuild lifecycle are modelled.

## Criterion: data.api_coverage

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - api_operation:api_post_tweet
  - api_operation:api_get_home_timeline
  - api_operation:api_follow_account
  - api_operation:api_unfollow_account
- must_not_claim:
  - A core operation is missing.
  - No operation records which functional requirement it supports.
- rationale: Post, timeline read, follow, and unfollow operations exist and each records its supported functional requirement.

## Criterion: data.contract_semantics

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - api_operation:api_post_tweet:consistency
  - api_operation:api_post_tweet:idempotency
  - api_operation:api_get_home_timeline:ordering
  - api_operation:api_get_home_timeline:pagination
- must_not_claim:
  - Posting is acknowledged before durable storage.
  - Timeline pages are unbounded or unordered.
- rationale: The contracts state durable acknowledgement, tweet id idempotency, newest-first ordering with serve-time merges, and cursor pagination with a bounded page.

## Criterion: arch.requirement_support

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_edge:e_append
  - graph_edge:e_outbox_tweets
  - graph_edge:e_publish
  - graph_edge:e_insert
  - graph_edge:e_timeline_read
  - graph_edge:e_follow_write
  - graph_edge:e_backfill_fetch
- must_not_claim:
  - A posted tweet has no asynchronous path to follower timeline state.
  - Timeline reads have no precomputed source.
- rationale: The graph shows durable append then event-driven fan-out into per-follower timelines, cache-first reads with a tweet-object multiget, and durable follow edges that reach the timeline.

## Criterion: arch.timeline_build_strategy

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_node:fanout_worker:annotations[1]
  - graph_node:recent_lists:annotations[1]
  - estimate:E2
  - deep_dive_turn:turn_probe_1_2
  - api_operation:api_get_home_timeline:ordering
- must_not_claim:
  - Every post fans out to every follower regardless of audience size.
  - The strategy is asserted with no post or read cost.
- rationale: A hybrid strategy is chosen and quantified: normal posts fan out on write, very-large-audience posts merge at serve time in the same order, and the post and read costs are stated.

## Criterion: arch.failure_behavior

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - graph_node:timeline_store:annotations[3]
  - graph_edge:e_timeline_read:annotations[0]
  - assumption:A6
  - deep_dive_turn:turn_probe_3_2
- must_not_claim:
  - A timeline tier loss blocks all reads.
  - Pipeline lag or staleness during degradation is hidden.
- rationale: Cache loss degrades to a throttled bounded rebuild, pipeline lag is monitored against the visibility bound and disclosed when breached, and timeline state is explicitly rebuildable cache.

## Criterion: arch.bottleneck_scaling

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - estimate:E1
  - estimate:E3
  - deep_dive_turn:turn_probe_1_2
  - deep_dive_turn:turn_probe_2_2
- must_not_claim:
  - Fan-out amplification for a very-large-audience post is ignored.
  - Read growth is assumed free.
- rationale: Celebrity posts, posting surges, read spikes, and state growth are each traced to a bounded mitigation: serve-time merges, lag-driven worker scaling, a cache-first read path, and a bounded window.

## Criterion: arch.deep_dive_reasoning

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - deep_dive_turn:turn_probe_1_2
  - deep_dive_turn:turn_probe_2_2
  - deep_dive_turn:turn_probe_3_2
- must_not_claim:
  - The candidate answered Deep Dives with only generic definitions.
  - The candidate's answers contradict the submitted architecture.
- rationale: The candidate traces a celebrity post, a posting surge, and a cold tier under a read spike concretely, with costs and trade-offs consistent with the design.

## Criterion: arch.consistency

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - requirement:FR2
  - api_operation:api_get_home_timeline:ordering
  - nfr:NFR3
  - graph_edge:e_insert
- must_not_claim:
  - The API, graph, and NFRs disagree about ordering, visibility lag, or follow behavior.
- rationale: Requirements, contract semantics, graph edges, and NFRs agree on newest-first order, the visibility bound, durable-before-acknowledge posting, and follow backfill.
