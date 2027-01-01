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
- `rate_limiter.json` — Rate Limiter, medium, problem and knowledge profile
  versions `1.0-draft`, rubric version `2.0-draft` (agent-authored draft;
  additional practice problem outside V1 release requirements; Strong fixture
  draft authored, other classes pending).

The third V1 problem, Distributed Lock Service, is not yet in the catalog.

The Rate Limiter calibration manifest is scaffolded at
`calibration/fixtures/rate-limiter/manifest.md`; the set has an agent-authored
Strong fixture draft and still needs the remaining authorable classes. Every
evaluation on the set is `unverified`.

## Authoring check: units and terms

- The Deep Dive quantity lint reads only the units listed in `_UNIT_FORMS` in
  `backend/src/groundwork/deep_dives/validation.py`. Reuse a supported unit
  where possible (for example `req/s`); if a problem needs a new rate,
  duration, or size unit, add it there and add a test. Keep rates, durations,
  and sizes in `allowed_quantities` in units the lint recognizes.
- Do not add plain count nouns (for example `users`, `tweets`, `requests`) to
  the unit table: a hypothetical count in an interviewer question such as
  "2 users" would be rejected as an unsourced quantity. Count anchors stay
  documented in facts and `allowed_quantities` without being linted units.
- A clarification answer may name a term from
  `backend/src/groundwork/interview/technology_terms.py` only when a declared
  fact does. A problem about one of those terms, such as rate limiting, must
  name it in its facts.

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

## Rate Limiter authoring inputs (§14.3)

The Rate Limiter profile is `backend/src/groundwork/catalog/data/rate_limiter.json`.
It is an agent-authored draft; the board has not reviewed it. It is an
additional practice problem outside the V1 release requirements (spec §14).

- **Identity and versions.** `problem_id: rate-limiter`, title `Rate Limiter`,
  difficulty `medium`; `problem_version` and `knowledge_profile_version` are
  `1.0-draft`, and `knowledge_profile_id` is `rate-limiter-kp`; `rubric_id` is
  `rate-limiter-rubric` with `rubric_version` `2.0-draft` (ADR 0008);
  interviewer profile `standard` version `1`.
- **Public prompt.** Design a rate limiter that protects a public API by
  restricting how many requests each API key can make. It should work across
  many API servers, tell clients when they have exceeded their limit, and let
  operators change plan limits without redeploying the API.
- **Private facts and baseline anchors.** Public HTTP API on many server
  instances; authenticated per-API-key limits; plans with limits operators can
  change without redeploying (only authorized operators); HTTP 429 with retry
  information; looser enforcement acceptable while limiter components are
  unavailable; not used for billing; a limiter outage must not take the API
  down. Numeric anchors: `F_DEFAULT_LIMIT` (10 req/s per key),
  `F_BURST` (20 requests), `F_ACCURACY` (5 percent over-admission),
  `F_ADDED_LATENCY` (5 ms p99), `F_AVAILABILITY` (99.99 percent),
  `F_REQUEST_RATE` (100000 req/s across all keys), `F_HOT_KEY_RATE` (1000
  req/s for one key), `F_ACTIVE_KEYS` (1000000 keys/day), `F_INSTANCES` (200
  server instances), and `F_PROPAGATION` (60 s).
- **Deliberately unspecified areas.** Counting window/refill semantics,
  multi-region behavior, anonymous traffic limits, extra limit dimensions,
  service-wide overload protection, remaining-allowance headers, and usage
  reporting (`U_WINDOW_SEMANTICS`, `U_MULTI_REGION`, `U_ANONYMOUS`,
  `U_DIMENSIONS`, `U_OVERLOAD`, `U_HEADERS`, `U_USAGE_REPORTING`).
- **Stress scenarios (§9, §14).** `SS_TRAFFIC_SURGE` (baseline
  `F_REQUEST_RATE`, stressed 1000000 req/s, declared minimum 10x);
  `SS_ABUSIVE_KEY` (baseline `F_HOT_KEY_RATE`, stressed 50000 req/s, declared
  minimum 10x); `SS_SLOW_COUNTERS` (baseline `F_ADDED_LATENCY`, stressed 200
  ms, declared minimum 10x). The deterministic validator rejects any scenario
  that does not exceed its baseline by its declared multiplier in the
  baseline's unit.
- **Concerns and rubric.** Six concerns (`counting_algorithm`,
  `distributed_accuracy`, `limiter_outage`, `decision_latency`,
  `counter_scaling_hot_keys`, `rule_distribution`) each carry relevance, design
  signals, concept-level probe seeds, expected considerations, related
  requirement/NFR areas, and rubric criterion IDs. Thirteen rubric criteria
  cover Scoping & NFRs, Data Model & APIs, and Architecture, Enforcement &
  Trade-offs; every criterion is covered by at least one concern.
  `allowed_quantities` is sourced from the declared facts and stress scenarios.
- **Reference solution.** Ordered sections `placement`, `algorithm`,
  `shared_state`, `degradation`, `configuration`, `scaling`, and `capacity`,
  plus alternatives and strong Deep Dive coverage.
- **Calibration fixture manifest.** `calibration_manifest` and
  `calibration/fixtures/rate-limiter/manifest.md` record the complete class
  matrix (`rl_strong`, `rl_mediocre`, `rl_broken`, `rl_unconventional`, and
  held-out `rl_adversarial`). An agent-authored Strong fixture draft
  (`rl_strong`) is checked in and not board-reviewed; the remaining authorable
  fixtures are pending. The held-out fixture content lives outside the
  repository. Every evaluation on this set is `unverified`.
