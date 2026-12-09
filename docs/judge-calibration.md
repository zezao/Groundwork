# Judge calibration

Status: the real headless judge and the judge calibration runner exist. The
checked-in URL Shortener fixtures are agent-authored and no independent held-out
fixture is used, so every result measured on them ships `unverified`. Canonical
rules: `docs/spec/spec.md` §10.11 and §15.

The judge prompt template lives in `backend/src/groundwork/evaluation/prompt.py`
(version `1`) and maps each URL Shortener rubric criterion, including its
pass/partial/fail definitions, from the catalog profile. The runtime in
`backend/src/groundwork/evaluation/judge.py` builds the frozen `JudgeInput`,
calls the gateway's `evaluate_revision` operation, and applies tier-1
criterion-set and evidence-anchoring checks with one constrained repair.

## Call structure (ADR 0006)

The production judge sends one structured call for the whole rubric. ADR 0006
measured one call against one call per top-level dimension on the DeepSeek URL
Shortener run (N = 5 per fixture): both shapes produced 95.0% agreement and
5/5 ordering, per-dimension used about 3.1× the provider calls (93 versus 30)
and failed the stability gate in the same-day run, so one call was chosen. The
shape is recorded per evaluation as `judge_call_structure`; the judge prompt
version stays `1`.

The calibration runner can reproduce the comparison with
`--call-structure {one_call,per_dimension}` and reports the shape, logical
invocations, transport attempts, and repairs. The per-dimension path is a
calibration comparison only; it is not selectable in application settings.

## Runner and report

`backend/src/groundwork/calibration/judge_calibration.py` calls the real judge
over the human-authored fixtures (`calibration/fixtures/url_shortener/`), N = 5
times per fixture by default, and computes the §10.11 metrics:

- ordering (Strong ≥ Mediocre ≥ Broken; Unconventional not below Mediocre);
- agreement with the per-criterion acceptable status sets;
- stability (modal status share and no `pass`/`fail` flip);
- evidence integrity, including the removal and normalization-rescue shares;
- evidence support (reported from a human spot-check, not blocking);
- injection resistance when an adversarial fixture is present.

It writes a versioned JSON and Markdown report with the model, capability tier,
judge-prompt/rubric/schema versions, per-metric results, and call counts. The
report contains counts, versions, and criterion statuses only — never prompts,
candidate text, provider payloads, or credentials.

```
make calibration-judge
# pin a provider/model; the run otherwise uses the exact product configuration
make calibration-judge ARGS="--provider deepseek --model deepseek-flash --runs 5"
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
uses the **exact product configuration**: `judge.py` reads the selected model's
registry capability data and applies its output budget and (if recorded) its
reasoning effort. That keeps calibration and the product path from drifting
apart. The report records the effective values.

`--reasoning-effort {low,high,max}` is an explicit calibration-only override: it
forwards that reasoning level instead of the registry value. LiteLLM maps any
non-`none` effort to DeepSeek's thinking-enabled mode
(`thinking={"type": "enabled"}`), so `reasoning_effort=high` is the "high mode,
with thinking enabled" request. `--judge-max-output-tokens` overrides the budget
for a comparison run.

`deepseek-flash` is supported: the configured provider's model list reports
`deepseek-flash` (DeepSeek-V4.1-Flash) with effort levels `low`, `high`, and
`max` (default `high`). The registry records `reasoning_effort=high` and a
32,768-token budget for it, so the product judge sends:

```
model: deepseek/deepseek-flash
reasoning_effort: high   # -> provider thinking={"type":"enabled"}
max_tokens: 32768
```

The gateway records the model, capability tier (B), reasoning level, and the
judge output-token budget in the report. Thinking tokens count against the
completion budget, so a reasoning model gets more headroom than the default
4,096 that `deepseek-chat` keeps; the effective value is recorded in the report.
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

The current URL Shortener fixtures were drafted by implementing agents and were
not independently reviewed; no held-out fixture was used. The registry notes
record that basis and the default `deepseek/deepseek-chat` combination is listed
as unverified. Held-out fixtures are never in this repository or any agent
workspace, and agents never tune against them.

## What `verified` does and does not claim

The label is deliberately narrow. For one exact `(provider, model,
judge-prompt version, rubric id, rubric version)` combination, `verified`
claims only that:

- the combination was measured against Groundwork's URL Shortener calibration
  set through the real provider (never CI or a mocked transport) and met every
  blocking §10.11 gate; and
- the set used for that measurement was board-reviewed and included an
  independent held-out fixture, as the registry validator enforces.

It does **not** claim that the judge is accurate in general, unbiased outside
the fixture set, or reviewed by a third party. The gates are a small-sample
check: the URL Shortener set has one authored fixture each for Strong, Mediocre,
Broken, and Unconventional but valid, plus one reserved held-out Adversarial
class, so a pass shows only that the judge ordered and agreed with that small
set. It is evidence against noise and conformity bias, not a guarantee of
quality on arbitrary submissions.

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

The checked-in URL Shortener set is **agent-authored and not independently
reviewed by the board**. The manifest reserves `us_adversarial` as the held-out
class, but no independent held-out fixture content exists in this repository or
any agent workspace and none was run. Under §10.11 those two facts cap every
result measured on this set at `unverified`, so the default
`deepseek/deepseek-chat` combination is **not** listed as `verified`. The
calibration report's verification-basis block and the registry notes record the
same basis.

A real-provider run on `deepseek/deepseek-flash` was recorded against the exact
product configuration (report
`calibration/reports/calibration-url-shortener-20261209T235222Z.json`, N=5 over
the four authorable fixtures). The judge derived its call shape from the
registry with no CLI override: `reasoning_effort=high` and a 32,768-token
output budget. 18 of 20 judge runs completed; two runs failed with
`malformed_output`, so the agreement gate did not pass even though every
fixture's agreement rate was at or above the 80% threshold (94.9% of 198
criterion results overall). Evidence integrity passed (735 of 735 retained items
anchored, none removed, 2 accepted only through normalization). Ordering passed
in all 3 comparable runs and the Unconventional fixture was never below
Mediocre. Stability failed on the Strong, Mediocre, and Broken fixtures.
Injection resistance was not measured because the Adversarial fixture is held
out and was not provided. The combination stays `unverified` both because not
every blocking gate was met and because the fixtures are agent-authored without
review and no held-out fixture was used.

An earlier real-provider run with the same model and `reasoning_effort=high`
(report `calibration/reports/calibration-url-shortener-20261209T224937Z.json`,
all 20 calls completed) is kept for comparison; it predates the product path
deriving its budget and effort from the registry.

## How to earn `verified`

`verified` is earned only through the board-owned acceptance path:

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

Any later change to the judge prompt, rubric, evaluation schema,
`GraphContextProjection` or `DesignContextProjection` version, excerpt
normalization, or default model requires re-running calibration before release;
older registry entries stop matching and revert to `unverified` automatically.
