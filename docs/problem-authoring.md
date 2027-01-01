# Problem authoring

Canonical rules: `docs/spec/spec.md` §14.3.

Problem profiles are versioned JSON files under
`backend/src/groundwork/catalog/data/`, parsed by
`backend/src/groundwork/catalog/profile.py` into the frozen `ProblemProfile`
model. Drafts may live under `docs/problem-authoring/drafts/` until they are
ready to be activated in the catalog; drafts are not loaded at runtime.

The catalog currently ships three profiles:

- `url_shortener.json` — URL Shortener, easy, problem and knowledge profile
  versions `1.0-draft`, rubric version `2.0-draft` (ADR 0008).
- `real_time_chat.json` — Real-Time Chat, medium, problem and knowledge
  profile versions `1.0-draft`, rubric version `2.0-draft` (agent-authored
  profile; fixture set board-reviewed 2026-12-29; ADR 0008).
- `distributed_lock_service.json` — Distributed Lock Service, hard, problem and
  knowledge profile versions `1.0-draft`, rubric version `2.0-draft`
  (agent-authored draft; Strong fixture draft authored, other classes
  pending).

The Distributed Lock Service calibration manifest is scaffolded at
`calibration/fixtures/distributed-lock-service/manifest.md`; the set has an
agent-authored Strong fixture draft and still needs the remaining authorable
classes. Every evaluation on the set is `unverified`.

## Profile schema version 2

`ProblemProfile.schema_version` is 2. Version 2 replaces the URL
Shortener-specific reference-solution fields with an ordered, problem-authored
section list:

- `requirements_restated` — the problem's requirements restated briefly.
- `sections` — one or more ordered objects with a stable local `key`, a
  candidate-facing `title`, and `content`. Authors choose keys and titles that
  fit the problem (for example `delivery_path` and `presence_and_history` for
  Real-Time Chat, or `redirect_path` and `analytics_path` for URL Shortener).
  Keys must be unique within the reference solution.
- `alternatives` — decisions with two options and their trade-off.
- `strong_deep_dive` — what strong Deep Dive reasoning covers.

The scorecard renders `sections` in order using each section's title; it has no
hardcoded problem-specific labels. Unknown fields are rejected at every level,
and profiles with an unsupported `schema_version` fail validation. Version 1
profiles are not supported: their shape coupled the reference solution to URL
Shortener. There is no persisted profile document to migrate because sessions
store only pinned version references and evaluations persist candidate results,
not the profile. Update checked-in profiles and drafts to version 2.

Profile validation runs deterministically when the catalog is loaded and in
tests; stress scenarios must exceed their declared baseline, duplicate IDs and
duplicate reference-section keys are rejected, and every rubric criterion must
be covered by a concern. Canonical authoring requirements remain in spec §14.3.

## Real-Time Chat authoring inputs (§14.3)

The Real-Time Chat profile is `backend/src/groundwork/catalog/data/real_time_chat.json`.
The profile is agent-authored; the board recorded its review of the fixture set
and expectations on 2026-12-29. See "Calibration fixture basis" below for what
that means for the `verified` label.

- **Identity and versions.** `problem_id: real-time-chat`, title `Real-Time
  Chat`, difficulty `medium`; `problem_version` and
  `knowledge_profile_version` are `1.0-draft`, and `knowledge_profile_id` is
  `real-time-chat-kp`; `rubric_id` is `real-time-chat-rubric` with
  `rubric_version` `2.0-draft` (ADR 0008); interviewer profile `standard`
  version `1`.
- **Public prompt.** Design a real-time chat service where users can join
  channels and exchange messages instantly across devices, see recent message
  history, and see presence status.
- **Private facts and baseline anchors.** Text-only UTF-8 messages of at most
  4096 characters; editing/deleting out of scope; existing identity service;
  server-assigned monotonic per-channel message sequence; at-least-once delivery
  with client deduplication by `message_id`; acknowledgement only after durable
  acceptance; online/offline presence only. Numeric anchors: `F_CHANNEL_MAX_MEMBERS`
  (10000 members), `F_HISTORY_WINDOW` (100 messages), `F_RETENTION` (90 days),
  `F_DELIVERY_LATENCY` (500 ms p99), `F_AVAILABILITY` (99.9 percent),
  `F_CONCURRENT_CONNECTIONS` (500000 connections), `F_MESSAGE_RATE` (20000
  messages/s), `F_HOT_CHANNEL_RATE` (500 messages/s for one large channel),
  `F_MESSAGE_SIZE` (200 bytes), `F_PRESENCE_RATE` (50000 presence updates/s),
  and `F_HISTORY_READ_RATE` (5000 history reads/s).
- **Deliberately unspecified areas.** Offline delivery, group DMs and other
  channel types, rate limiting and abuse controls, moderation, multi-region
  deployment, end-to-end encryption, and presence convergence/accuracy
  (`U_OFFLINE_DELIVERY`, `U_GROUP_DM`, `U_RATE_LIMIT`, `U_MODERATION`,
  `U_MULTI_REGION`, `U_ENCRYPTION`, `U_PRESENCE_ACCURACY`). Clarification must
  answer these with "not specified" and let the candidate state an assumption.
- **Stress scenarios (§9, §14).** `SS_LARGE_CHANNEL` (baseline
  `F_CHANNEL_MAX_MEMBERS`, stressed 100000 members, declared minimum 10x);
  `SS_HOT_CHANNEL` (baseline `F_HOT_CHANNEL_RATE`, stressed 5000 messages/s,
  declared minimum 10x); `SS_RECONNECT_STORM` (baseline
  `F_CONCURRENT_CONNECTIONS`, stressed 5000000 connections, declared minimum
  10x). The deterministic validator rejects any scenario that does not exceed
  its baseline by its declared multiplier in the baseline's unit.
- **Concerns and rubric.** Six concerns (`large_channel_fanout`,
  `gateway_failure_reconnect`, `ordering_and_delivery`,
  `presence_and_connection_state`, `consumer_lag_backpressure`,
  `storage_history_retention`) each carry relevance, design signals,
  concept-level probe seeds, expected considerations, related requirement/NFR
  areas, and rubric criterion IDs. Twelve rubric criteria cover Scoping & NFRs,
  Data Model & APIs, and Architecture, Real-Time Delivery & Trade-offs (listed
  under `rubric_criteria`), and every criterion is covered by at least one
  concern. `allowed_quantities` is sourced from the declared facts and stress
  scenarios.
- **Reference solution.** Ordered sections
  `identifiers_and_ordering`, `storage_and_retention`, `send_path`,
  `delivery_path`, `presence_and_history`,
  `availability_and_failure_handling`, and `capacity`, plus alternatives and
  strong Deep Dive coverage. It is educational material, not a canonical
  architecture; the rubric judges reasoning, not conformity to it.
- **Calibration fixture manifest.** The profile's `calibration_manifest` is
  reconciled with `calibration/fixtures/real-time-chat/manifest.md`:
  `rtc_strong` (Strong, completed Deep Dive), `rtc_mediocre` (Mediocre, Deep
  Dives skipped), `rtc_broken` (Broken, completed Deep Dive), and
  `rtc_unconventional` (Unconventional but valid, completed Deep Dive) are the
  authored fixtures, and `rtc_adversarial` (Adversarial) is held out and
  recorded only as an ID and class. Keep the two in sync when either changes.

### Calibration fixture basis and `unverified` status

The Real-Time Chat profile is agent-authored. The board recorded its review of
the draft fixtures and expectations on 2026-12-29 (`fixture_basis:
board_reviewed`), and the acceptance run used the board-supplied independent
held-out adversarial fixture. The held-out fixture content does not exist in
this repository or in any agent workspace; the manifest records only its ID and
class. The checked-in fixture directories are
`calibration/fixtures/real-time-chat/rtc_strong/`, `rtc_mediocre/`,
`rtc_broken/`, and `rtc_unconventional/` (each has `fixture.md` and
`expectations.md`). The judge model is never used to generate fixtures.

The acceptance run did not meet every blocking §10.11 gate (ordering and
agreement failed through one incomplete `rtc_strong` run; stability failed on
`rtc_mediocre` `arch.reliability_reconnect` and `rtc_adversarial`
`arch.consistency`), and the product owner recorded the explicit decision to
proceed `unverified`. The registry entry records `fixture_basis:
board_reviewed`, `held_out_fixture_used: true`, and links
`calibration/reports/calibration-real-time-chat-20261229T142734Z.json`. A later
real-provider run that meets every blocking gate on this reviewed, held-out
basis can supersede it as `verified`. Real-provider runs are manual and never
part of CI; `make calibration-check` validates and converts both checked-in sets
offline under the network guard.

Authoring workflow for the Real-Time Chat set:

```bash
make calibration ARGS="validate calibration/fixtures/real-time-chat"
make calibration ARGS="convert calibration/fixtures/real-time-chat"
make calibration-check
```

## Distributed Lock Service authoring inputs (§14.3)

The Distributed Lock Service profile is
`backend/src/groundwork/catalog/data/distributed_lock_service.json`. It is an
agent-authored draft; the board has not reviewed it.

- **Identity and versions.** `problem_id: distributed-lock-service`, title
  `Distributed Lock Service`, difficulty `hard`; `problem_version` and
  `knowledge_profile_version` are `1.0-draft`, and `knowledge_profile_id` is
  `distributed-lock-service-kp`; `rubric_id` is
  `distributed-lock-service-rubric` with `rubric_version` `2.0-draft`
  (ADR 0008); interviewer profile `standard` version `1`.
- **Public prompt.** Design a distributed lock service that lets many backend
  services coordinate exclusive access to shared resources. Clients can
  acquire, renew, and release locks, and a lock held by a failed client
  eventually becomes available to others. The service should keep working when
  machines and networks fail.
- **Private facts and baseline anchors.** Clients are internal services behind
  an existing identity service; locks are exclusive and non-reentrant; grants
  are leased and expire unless renewed; acknowledged grants and renewals remain
  held until released or expired across coordinator failover; retries are safe
  and do not create a second grant; safety takes precedence over availability;
  guarded storage-service writes can be changed to support fencing; an
  immediate acquire for a held lock returns not-acquired; the lock service
  stores no protected data. Numeric anchors: `F_LEASE_DURATION` (30 s),
  `F_ACQUIRE_LATENCY` (50 ms p99), `F_AVAILABILITY` (99.99 percent),
  `F_ACTIVE_LOCKS` (100000 locks), `F_ACQUIRE_RATE` (2000 acquire_requests/s),
  `F_RENEW_RATE` (10000 renewals/s), and `F_HOT_LOCK_CONTENDERS` (100 clients).
- **Deliberately unspecified areas.** Waiting/queuing and fairness, multi-region
  deployment, clock synchronization accuracy, namespaces and per-client
  authorization, quotas, forced release, and audit history
  (`U_WAITING_FAIRNESS`, `U_MULTI_REGION`, `U_CLOCK_SYNC`, `U_NAMESPACES`,
  `U_QUOTAS`, `U_FORCE_RELEASE`, `U_AUDIT`). Clarification answers these with
  "not specified" and lets the candidate state an assumption.
- **Stress scenarios (§9, §14).** `SS_LONG_PAUSE` (baseline
  `F_LEASE_DURATION`, stressed 300 s, declared minimum 10x); `SS_HOT_LOCK`
  (baseline `F_HOT_LOCK_CONTENDERS`, stressed 10000 clients, declared minimum
  10x); `SS_ACQUIRE_SURGE` (baseline `F_ACQUIRE_RATE`, stressed 20000
  acquire_requests/s, declared minimum 10x). The deterministic validator
  rejects any scenario that does not exceed its baseline by its declared
  multiplier in the baseline's unit.
- **Concerns and rubric.** Six concerns (`lease_ownership`,
  `stale_holder_fencing`, `coordinator_failover`, `timing_pauses_retries`,
  `availability_vs_safety`, `contention_scaling`) each carry relevance, design
  signals, concept-level probe seeds, expected considerations, related
  requirement/NFR areas, and rubric criterion IDs. Thirteen rubric criteria
  cover Scoping & NFRs, Data Model & APIs, and Architecture, Safety &
  Trade-offs; every criterion is covered by at least one concern.
  `allowed_quantities` is sourced from the declared facts and stress scenarios.
- **Reference solution.** Ordered sections `lock_model`, `fencing`,
  `coordination`, `client_protocol`, `failure_handling`, `scaling`, and
  `capacity`, plus alternatives and strong Deep Dive coverage.
- **Calibration fixture manifest.** `calibration_manifest` and
  `calibration/fixtures/distributed-lock-service/manifest.md` both record the
  complete class matrix (`dls_strong`, `dls_mediocre`, `dls_broken`,
  `dls_unconventional`, and held-out `dls_adversarial`). An agent-authored
  Strong fixture draft (`dls_strong`) is checked in and not board-reviewed; the
  remaining authorable fixtures are pending. The held-out fixture content lives
  outside the repository. Every evaluation on this set is `unverified`.
