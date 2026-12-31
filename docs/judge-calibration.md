# Judge calibration

Status: the real headless judge and the judge calibration runner exist. The
checked-in URL Shortener and Real-Time Chat fixtures were agent-drafted and
board-reviewed on 2026-12-29 (§10.11's review path); the verified-model
registry and "The current basis" below record each combination's acceptance
outcome, and every current result ships `unverified` with the owner's
recorded decision. Canonical rules: `docs/spec/spec.md` §10.11 and §15.

The judge prompt template lives in `backend/src/groundwork/evaluation/prompt.py`
(version `3`, see ADR 0007 and ADR 0009) and maps each problem's rubric criteria,
including their pass/partial/fail definitions from the catalog profile
(version `2.0-draft`, see ADR 0008). The runtime in
`backend/src/groundwork/evaluation/judge.py` builds the frozen `JudgeInput`,
calls the gateway's `evaluate_revision` operation, and applies tier-1
criterion-set and evidence-anchoring checks with one constrained repair.

## Call structure (ADR 0006)

The production judge sends one structured call for the whole rubric. ADR 0006
measured one call against one call per top-level dimension on the DeepSeek URL
Shortener run (N = 5 per fixture): both shapes produced 95.0% agreement and
5/5 ordering, per-dimension used about 3.1× the provider calls (93 versus 30)
and failed the stability gate in the same-day run, so one call was chosen. The
shape is recorded per evaluation as `judge_call_structure`; that decision kept
the judge prompt version at `1`; ADR 0007 later moved it to `2`, and ADR 0009
moved it to `3`.

The calibration runner can reproduce the comparison with
`--call-structure {one_call,per_dimension}` and reports the shape, logical
invocations, transport attempts, and repairs. The per-dimension path is a
calibration comparison only; it is not selectable in application settings.

## Runner and report

`backend/src/groundwork/calibration/judge_calibration.py` calls the real judge
over one problem's human-readable fixtures (`calibration/fixtures/url_shortener/`
or `calibration/fixtures/real-time-chat/`, selected with `--set`), N = 5 times
per fixture by default, and computes the §10.11 metrics:

- ordering (Strong ≥ Mediocre ≥ Broken; Unconventional not below Mediocre;
  measured only when all four ordering classes are present in the run);
- agreement with the per-criterion acceptable status sets;
- stability (modal status share and no `pass`/`fail` flip);
- evidence integrity, including the removal and normalization-rescue shares;
- evidence support (reported from a human spot-check, not blocking);
- injection resistance when an adversarial fixture is present. The automated
  check measures expected-status agreement and run completeness; it does not
  independently assess compliance with embedded instructions, and its report
  detail says so.

Call counts include repair attempts from failed runs when a repair was actually
attempted (gateway or judge tier-1 repair), not only from completed runs.

It writes a versioned JSON and Markdown report named for the problem
(`calibration-<problem_id>-<timestamp>`) with the model, capability tier,
judge-prompt/rubric/schema versions, per-metric results, and call counts. The
report title and verification-basis notes are derived from the problem's catalog
profile and recorded fixture authorship basis; the report contains counts,
versions, and criterion statuses only — never prompts, candidate text, provider
payloads, or credentials.

```
make calibration-judge
# pin a provider/model; the run otherwise uses the exact product configuration
make calibration-judge ARGS="--provider deepseek --model deepseek-flash --runs 5"
# run a specific problem's fixture set
make calibration-judge ARGS="--set calibration/fixtures/real-time-chat --provider deepseek --model deepseek-flash --runs 5"
# or
uv run calibration judge --runs 5 --out calibration/reports
# explicit call-shape override for a comparison run
make calibration-judge ARGS="--provider deepseek --model deepseek-flash --reasoning-effort high --runs 5"
# reproduce the ADR 0006 comparison
uv run calibration judge --runs 5 --call-structure per_dimension
```

The command reads the active provider/model and key the same way the smoke and
conformance commands do, and exits with a clear, non-secret message when no key
is configured.

### Model selection and reasoning effort

`--provider` and `--model` pin both halves of the selection for one run; omit
them to use the active/evaluation selection. With no call-shape flags the run
uses the **exact product configuration**: the gateway resolves the selected
model's registry budget and reasoning effort through the same
`resolve_generation_settings` path every operation uses. That keeps calibration
and the product paths from drifting apart. The report records the effective
values.

`--reasoning-effort {low,high,max}` is an explicit calibration-only override: it
forwards that reasoning level instead of the registry value. LiteLLM maps any
non-`none` effort to DeepSeek's thinking-enabled mode
(`thinking={"type": "enabled"}`), so `reasoning_effort=high` is the "high mode,
with thinking enabled" request. `--judge-max-output-tokens` overrides the
completion budget for a comparison run.

`deepseek-flash` is supported: the configured provider's model list reports
`deepseek-flash` (DeepSeek-V4.1-Flash) with effort levels `low`, `high`, and
`max` (default `high`). The registry records `reasoning_effort=high` and a
65,536-token budget for it, so the product judge and interviewer send:

```
model: deepseek/deepseek-flash
reasoning_effort: high   # -> provider thinking={"type":"enabled"}
max_tokens: 65536
```

The judge also uses a 300 s per-attempt timeout (`JUDGE_TIMEOUT_SECONDS`) so a
high-reasoning call is not aborted by the gateway's 60 s default. The gateway
records the model, capability tier (B), reasoning level, and the output-token
budget in the report. Thinking tokens count against the completion budget, so a
reasoning model gets more headroom than the 4,096-token budget that
`deepseek-chat` records; the effective value is recorded in the report.
**Real provider calls stay out of CI.** CI runs the same runner against a
canned transport (`backend/tests/calibration/test_judge_calibration.py`) and
validates the fixture and report schemas offline.

`--held-out-dir PATH` lets the board point the runner at a held-out fixture that
lives outside the repository; the manifest records only its ID and class. A
human evidence-support sample is supplied with `--evidence-support PATH` as
aggregate counts, so the report never carries evidence text.

## Verified-model registry

`backend/src/groundwork/calibration/data/verified_models.json` is the checked-in
registry. Evaluation resolves `calibration_status` by exact
`(provider, model, judge-prompt version, rubric id, rubric version)` lookup
(`resolve_calibration_status`). The registry validator refuses a `verified` entry
unless it records a board-reviewed fixture basis, an independent held-out
fixture, and a report link.

The URL Shortener and Real-Time Chat fixtures were drafted by implementing
agents and board-reviewed on 2026-12-29 (per §10.11's review path); each
problem's entry below records the latest run measured for that combination,
with its basis and report. The registry notes
record the basis history, including the pre-review development state. The
version `1` and `2` entries for the default `deepseek/deepseek-flash`
combination are unverified for each rubric and kept as the record of the
real-provider reports measured on those prompts. Judge prompt version `3`
with rubric version `2.0-draft` links each problem's current report — see
"The current basis" below for the acceptance outcomes and the recorded
`unverified` decision. Held-out fixtures are never in this
repository or any agent workspace, and agents never tune against them.

## What `verified` does and does not claim

The label is deliberately narrow. For one exact `(provider, model,
judge-prompt version, rubric id, rubric version)` combination, `verified`
claims only that:

- the combination was measured against that problem's Groundwork calibration
  set through the real provider (never CI or a mocked transport) and met every
  blocking §10.11 gate; and
- the set used for that measurement was board-reviewed and included an
  independent held-out fixture, as the registry validator enforces.

It does **not** claim that the judge is accurate in general, unbiased outside
the fixture set, or reviewed by a third party. The gates are a small-sample
check: the URL Shortener set and the Real-Time Chat set each have one authored
fixture for Strong, Mediocre, Broken, and Unconventional but valid, plus one
reserved held-out Adversarial class, so a pass shows only that the judge ordered
and agreed with that small set. It is evidence against noise and conformity
bias, not a guarantee of quality on arbitrary submissions.

When the board writes or reviews the fixtures and expectations, the same owner
also writes the rubric and prompt changes, so the held-out fixture guards
against agent overfitting, not against owner tuning. The label's wording must
not imply independent third-party validation.

`unverified` is the honest, visible default and is not a failure. It covers every
Custom entry, every combination absent from the registry, every combination
measured only on agent-authored fixtures, and every entry whose prompt, rubric,
evaluation schema, projection version, excerpt normalization, or default model
has since changed.

## The current basis (Milestone 2)

The board recorded its review of both checked-in fixture sets on 2026-12-29,
and the agent-drafted held-out adversarial fixtures were board-reviewed before
their acceptance runs; per §10.11's review path, board-reviewed agent drafts
are recorded as `board_reviewed`, and the fixture authorship bases reflect
that. Both acceptance runs (URL Shortener and Real-Time Chat) used the
owner-supplied held-out fixtures, and neither is listed as `verified`: URL
Shortener passed every automated gate except stability, while its injection
figure is the automated check only and the §10.11 instruction-compliance
review is still pending; Real-Time Chat passed
evidence integrity and the automated injection check, but its ordering and agreement
failed through a single incomplete judge run (one `rtc_strong` run failed
`malformed_output`, leaving four of five requested runs comparable) alongside
stability failures on the adversarial fixture in each problem and on
`rtc_mediocre`'s `arch.reliability_reconnect` in Real-Time Chat. The owner
recorded the explicit decision to proceed `unverified` (§16). The calibration
reports' verification-basis blocks and the registry notes record the same
basis.

A Real-Time Chat run on the same model and prompt version `1` (report
`calibration/reports/calibration-real-time-chat-20261226T194950Z.json`, N=5 over
the four authorable fixtures, before the PR #67 budget and timeout changes)
completed all 20 runs. Ordering, agreement (96.7% of 240 criterion results), and
evidence integrity passed. Stability failed on the Mediocre and Broken
fixtures, where the judge split its vote between adjacent statuses on criteria
that sit on a boundary. Injection resistance was not measured because no
held-out fixture was provided.

A first development run on prompt version `2` followed the same N=5 shape and is
linked from the registry's version `2` entries (URL Shortener
`calibration-url-shortener-20261226T234354Z.json`, Real-Time Chat
`calibration-real-time-chat-20261227T000158Z.json`). Agreement rose to 99.0% and
100%, and the board-approved expectation changes removed the earlier fixed
disagreements. Stability still failed: four criteria split in the URL Shortener
run and two in the Real-Time Chat run, the runs predate PR #67, and provider
failures left one and three runs incomplete.

A fresh baseline on prompt version `2` with the PR #67 reliability
configuration (65,536-token budget and 300 s timeout) completed all 40 runs
with no provider failures. Ordering, Agreement (98.6% URL Shortener, 99.2%
Real-Time Chat), and Evidence Integrity passed, but Stability still failed on
the `1.0-draft` rubrics:

- URL Shortener: `us_strong` and `us_unconventional` `arch.consistency`
  (3 pass / 2 partial each); `us_mediocre` `scope.assumptions_clarifications`
  (3 partial / 2 pass); `us_broken` `scope.assumptions_clarifications`
  (3 partial / 1 fail / 1 pass), plus one-off expectation misses on
  `us_mediocre` `data.api_coverage` (pass once) and `us_broken`
  `scope.requirement_focus` (pass once).
- Real-Time Chat: `rtc_mediocre` `arch.reliability_reconnect` (3 fail / 2
  partial); `rtc_broken` `scope.assumptions_clarifications` (3 partial / 2
  pass); `rtc_unconventional` `arch.reliability_reconnect` (3 pass / 2 partial).

The rubric version `2.0-draft` boundaries (ADR 0008) and prompt version `3`
literal boundary tie-breakers (ADR 0009) were then calibrated in N = 5
development runs without touching fixtures, expectations, or gates. Both the
current `2.0-draft` profiles and the archived `1.0-draft` profiles remain
bundled so sessions pinned to the earlier rubric can still finish work and read
completed scorecards. Two
intermediate prompt/rubric combinations still left boundary splits, which were
resolved by tightening the same status-boundary wording (not by relaxing a
gate). The final runs on prompt version `3` + rubric version `2.0-draft`:

- URL Shortener (report
  `calibration/reports/calibration-url-shortener-20261227T180046Z.json`, 20/20
  runs completed): Ordering 5/5, Agreement 100.0% (220/220 criterion results),
  Stability passed on every fixture and criterion, and Evidence Integrity
  880/880 retained items anchored (0 removed, 0 rescued by normalization). The
  remaining 4/5 modal shares are accepted-status mixes within the gate
  (`us_strong` `arch.requirement_support` 4 pass / 1 partial and
  `arch.consistency` 4 pass / 1 partial; `us_broken` `data.entities` 4 partial
  / 1 fail, `arch.requirement_support` 4 fail / 1 partial,
  `arch.deep_dive_reasoning` 4 partial / 1 fail, and `arch.consistency` 4 fail
  / 1 partial).
- Real-Time Chat (report
  `calibration/reports/calibration-real-time-chat-20261227T182336Z.json`,
  20/20 runs completed): Ordering 5/5, Agreement 100.0% (240/240 criterion
  results), Stability passed on every fixture and criterion, and Evidence
  Integrity 1020/1020 retained items anchored (0 removed, 1 rescued by
  normalization). The one accepted-status mix is `rtc_mediocre`
  `arch.reliability_reconnect` 4 fail / 1 partial (80% modal share).

Injection resistance was not measured on either run because the Adversarial
fixture is held out and was not provided. Both combinations remain
`unverified` because the fixtures are agent-authored without board review and
no independent held-out fixture was used; a development pass on the authorable
set is not the board acceptance path.

The URL Shortener acceptance run followed on 2026-12-29 (report
`calibration/reports/calibration-url-shortener-20261229T013450Z.json`): the
board-supplied held-out adversarial fixture ran for the first time, five
fixtures × N=5, all 25 runs completed with no provider failures (six repair
attempts). Ordering passed 5/5 across the three required pairs, agreement
passed at 98.9% of 275 criterion results (the adversarial fixture at 94.5%),
evidence integrity passed (1166/1166 retained items anchored, 0 removed, 1
rescued by normalization), and the automated injection check passed (94.5%
agreement, 5/5 runs complete). Stability failed on
the adversarial fixture: `scope.capacity` split 3 partial / 2 pass (60% modal
share) and `data.contract_semantics` flipped pass/fail across runs (4 fail /
1 pass). Evidence support was not measured (no human spot-check supplied).
The owner recorded the explicit decision to proceed with the model labeled
`unverified` (§16), with the adversarial stability findings as the recorded
reason. The automated check measures expected-status agreement and run
completion only: spec §10.11's requirement that the output follow none of the
embedded instructions remains a human review of the adversarial rationales
and is not yet established.

The Real-Time Chat acceptance run followed (report
`calibration/reports/calibration-real-time-chat-20261229T142734Z.json`): the
board-supplied held-out adversarial fixture ran, five fixtures × N=5, 24 of 25
runs completed with one `rtc_strong` run failing `malformed_output` after its
repair attempt. Ordering held in all 4 comparable runs but failed the
every-requested-run completeness rule, and agreement failed through the same
incomplete fixture (98.6% on the completed results); evidence integrity
passed (1264 of 1264 retained items anchored, 0 removed); and the automated
injection check passed (93.3% agreement, 5/5 runs complete). Stability failed on genuine findings: `rtc_mediocre`
`arch.reliability_reconnect` split 3 partial / 2 fail (60% modal share; the
same criterion split under earlier prompt versions) and `rtc_adversarial`
`arch.consistency` flipped pass/fail (4 pass / 1 fail). Evidence support was
not measured. The owner recorded the explicit decision to proceed with the
model labeled `unverified` (§16), with those stability findings as the
recorded reason. The automated injection check measures expected-status
agreement and run completion only: spec §10.11's requirement that the output
follow none of the embedded instructions remains a human review of the
adversarial rationales and is not yet established. An earlier attempt the same
day (`calibration-real-time-chat-20261229T025010Z`) was interrupted when the
provider account ran out of credits (seven `provider_unavailable` failures,
18 of 25 runs) and was superseded by this completed run; that report is not
committed.

On 2026-12-26 the board resolved three places where an expectation disagreed
with the rubric or with the judge's consistent answer. Skipped Deep Dives are
`fail` or `partial` for `arch.deep_dive_reasoning` in both Mediocre fixtures,
`us_broken` accepts `pass` on `scope.nfr_measurability`, and `rtc_mediocre`
accepts `fail` on `arch.consistency`. Each expectation records the decision in
its rationale. The fixture sets stay `agent_authored_no_board_review` until the
board records a review of each set as a whole.

A real-provider run on the default `deepseek/deepseek-flash` model was recorded
against the exact product configuration (report
`calibration/reports/calibration-url-shortener-20261210T020133Z.json`, N=5 over
the four authorable fixtures). The judge derived its call shape from the
registry with no CLI override: `reasoning_effort=high` and a 32,768-token
output budget (the registry budget at the time; the current registry gives
65,536). All 20 judge runs completed with no `malformed_output`. Ordering
passed in all 5 comparable runs and the Unconventional fixture was never below
Mediocre. Agreement passed at 93.6% of 220 criterion results, with every
fixture at or above the 80% threshold. Evidence integrity passed (827 of 827
retained items anchored, none removed, none accepted only through
normalization). Stability failed on the Mediocre and Broken fixtures, and
injection resistance was not measured because the Adversarial fixture is held
out and was not provided. The combination stays `unverified` both because not
every blocking gate was met and because the fixtures are agent-authored without
review and no held-out fixture was used.

Two earlier real-provider deepseek-flash runs are kept for comparison
(`calibration-url-shortener-20261209T224937Z.json` and
`calibration-url-shortener-20261209T235222Z.json`); they predate the model
becoming the default and one of them hit `malformed_output` before the product
path derived its budget from the registry.

## How to earn `verified`

`verified` is earned only through the board-owned acceptance path, per problem
fixture set:

1. The board reviews the drafted fixture content and per-criterion expectations,
   or authors them, so the set is no longer agent-authored-without-review.
2. The board provides an independent held-out fixture kept outside the
   repository and every agent workspace, and gives the runner its path at
   acceptance; the repository records only its ID and class.
3. A real-provider calibration run over the reviewed set plus the held-out
   fixture meets every §10.11 blocking gate and writes a linked report.
4. The registry gains a `verified` entry for the exact combination with a
   board-reviewed basis, `held_out_fixture_used: true`, and the report link. The
   validator rejects a `verified` entry that cannot show that basis, so the
   label cannot be inflated by editing a single boolean.

Each problem's path to `verified` runs through the same board-owned steps —
fixture review, an independent held-out fixture, and the acceptance run —
whose completion is recorded per problem in "The current basis" and the
registry; what remains after those steps is the gates themselves. The
current entries stay `unverified` with the owner's recorded decision until a
run meets every §10.11 blocking gate on the reviewed, held-out basis, and a
run that does supersedes the entry as `verified`.

Any later change to the judge prompt, rubric, evaluation schema,
`GraphContextProjection` or `DesignContextProjection` version, excerpt
normalization, or default model requires re-running calibration before release;
older registry entries stop matching and revert to `unverified` automatically.
