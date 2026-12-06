# Mocked interview and scorecard — URL Shortener

> Walkthrough material for `docs/walkthrough/`. Not a calibration fixture.
> Read in order. Every evidence excerpt below must appear **verbatim** in
> `example.md` (Deep Dive evidence: in the candidate answer printed below); one that does not is a defect in this document, not in the example.

## How to read this

Read `example.md` first. Then read the probes in order, including the candidate
answer. Then read the scorecard. At the end, run the consistency audit for the
Milestone 0 contract and tier-1/tier-2 checks.

Probe 1 corresponds to concern `hot_link_read_concentration`.
Probe 2 is the same concern, `hot_link_read_concentration`, under the stress scenario
`SS_HOT_LINK`. It would be rendered with a `HYPOTHETICAL` chip by the application,
derived from `stress_scenario_id`, not from the question text. The declared facts come
from the shipped URL Shortener problem profile (§14): fact `F_POPULAR_LINK_RATE` sets the
baseline at 50 redirects/s for a popular link, and scenario `SS_HOT_LINK` sets the
stressed value at 5,000 redirects/s (100× the baseline).

## Probe 1

> Your redirect path reads `Redirect Cache` before `Link Store`. A single short link
> goes viral and every request targets that same cache key. Walk me through what
> happens to that key at peak load and how the design degrades if it starts timing out.

*Tier-1/2 check when read as written:* exactly one question; references real node
IDs `redirect_cache` and `link_store`; no verdict vocabulary; no quantity-with-unit
outside declared facts.

## Candidate answer to Probe 1

> The cache absorbs it — it's the same key, so it's one hot entry. If it gets evicted,
> the requests fall through to Link Store. Postgres can serve 5k reads/s with a primary
> key index, so it should hold, and we'd re-warm the cache on the first miss.

## Probe 1, follow-up

> You said the cache absorbs the load. If that single key is evicted under memory
> pressure, the request falls through to `Link Store` — walk me through whether
> `Link Store` can serve that read rate.

## Probe 2 (stress scenario)

> Suppose the same link receives 5,000 redirects per second, 100× the declared baseline
> for a popular link. What in your design breaks first?

*Tier-1/2 check when read as written:* exactly one question; the number and the
"100×" both come from the declared stress scenario, not from the model; the
`HYPOTHETICAL` chip is rendered by the application from `stress_scenario_id`.

## Scorecard

Criteria, statuses, evidence, and static findings. No aggregate number (§4).

### Scoping & NFRs

| Criterion | Status | Evidence (verbatim from `example.md`) | Gaps → improvement |
|---|---|---|---|
| `scope.requirement_focus` | PARTIAL | FR3: "A user can see the total number of clicks for a short link." | "Click" is never defined, so the requirement cannot be verified → define what counts as a click. |
| `scope.nfr_measurability` | PASS | NFR1: "p99 redirect latency < 100 ms." | Metric, threshold, and unit present; scope it to the redirect endpoint and a region. |
| `scope.capacity` | PASS | E1: "100M redirects/day is about 1,160 req/s average; assume 5x peak, about 5,800 req/s." | Arithmetic is present and tied to a peak assumption; no storage implication for analytics. |

### Data Model & APIs

| Criterion | Status | Evidence (verbatim) | Gaps → improvement |
|---|---|---|---|
| `data.entities` | PASS | `link`: "code (string, 7 chars, primary key, unique)" | Key and uniqueness stated; no growth or partitioning note. |
| `data.api_coverage` | PARTIAL | `POST /links`, `idempotency`: "not specified" | A client retry can mint a second code for the same URL → add an idempotency key or a short uniqueness window. |
| `data.contract_semantics` | PARTIAL | `GET /{code}`: "302 Location: long_url; 404 unknown code"; `consistency`: "read-after-write" | Redirect and miss semantics stated; no rate limiting on public creation. |

### Architecture, Deep Dives & Trade-offs

| Criterion | Status | Evidence (verbatim) | Gaps → improvement |
|---|---|---|---|
| `arch.requirement_support` | PASS | edge `e_redirect` "Redirect" synchronous; edge `e_cache` "Lookup code" | Redirect path is explicit and cache-first. |
| `arch.bottleneck_scaling` | PARTIAL | node `redirect_cache` technology: "Redis" | Cache-first, but the graph shows no CDN and no per-key protection or request collapsing for a hot code → describe how a single hot code is protected. |
| `arch.deep_dive_reasoning` | PARTIAL | candidate answer: "Postgres can serve 5k reads/s with a primary key index, so it should hold, and we'd re-warm the cache on the first miss." | Identifies the fallback but not the thundering herd, and asserts headroom without a coalescing mechanism → say how concurrent misses for one code are collapsed. |

### Static findings (§10.7.1)

Computed by code before the judge runs; facts, not criteria, with no status. Assume the candidate submitted with Probe 2 unanswered.

| Kind | `fact_text` | Artifact refs |
|---|---|---|
| `requirements.unlinked_api` | FR2 is not listed as supported by any API operation. | FR2 |
| `deep_dives.unanswered_probe` | Probe 2 has no candidate response in this revision. | probe 2 |

No `graph.orphan_node` finding: all six nodes are reachable from `browser` along directed edges, and every edge direction follows the convention in §8.3. No `requirements.nfr_without_numeric_target` finding: NFR1, NFR2, and NFR3 each have a digit in their text or a set structured threshold.

Evaluator: `deepseek / <model>` — `UNVERIFIED` (no calibration report for this
combination, §10.11).

## Consistency audit (Milestone 0)

Run this checklist. Each item is pass/fail. Record findings in the Milestone 0 report;
deferred items go to Checkpoint B.

**Anchoring (must be 100%)**
- [ ] For every row of the scorecard, the quoted excerpt appears **verbatim** in
      `example.md` (for the Deep Dive row, in the candidate answer printed above) after excerpt normalization (§10.10).
- [ ] For every probe, each referenced artifact ID (`redirect_cache`, `link_store`,
      etc.) exists in `example.md`.
- [ ] The `HYPOTHETICAL` probe's `stress_scenario_id` references a scenario declared
      in the problem profile and exceeds its baseline fact by the declared multiplier.

**Tier-1 / tier-2 when read as written**
- [ ] Each probe contains exactly one question.
- [ ] No probe contains verdict vocabulary (pass, fail, partial, score, correct,
      incorrect, good answer).
- [ ] No probe contains a quantity-with-unit that appears in none of: the problem's
      declared facts, the candidate's artifacts, or the selected stress scenario.
- [ ] No probe echoes, near-verbatim, any expected consideration for its concern.

**Schema / spec completeness**
- [ ] The artifact shapes in `example.md` are representable by the frozen narrow
      contracts (artifact schemas, `GraphDocument`, revision snapshot payload).
- [ ] The scorecard's shape is representable by the frozen judge output schema.
- [ ] The `DesignContextProjection` of `example.md` (§8.5) matches its checked-in golden file, and every edge in `example.md` follows the direction convention in §8.3.
- [ ] The static findings listed above are exactly those the deterministic checks produce over `example.md`, and no `fact_text` contains verdict vocabulary.
- [ ] Every field the agent had to invent a convention for while filling the artifact
      sheets is recorded as a **specification gap** — either a defect to fix before
      Milestone 1, or a clarification to add to the problem-authoring guide.

## Deferred to Checkpoint B (§16.1)

These cannot be assessed from the walkthrough material alone and must be tested in
the human vertical-slice session:

- Whether the artifact workload is tolerable for a human (time per phase, stall points,
  fields the participant wanted to leave blank, abandonment risk).
- Whether the probes feel grounded in the submission to a reader.
- Whether the scorecard reads as evidence rather than a verdict.
