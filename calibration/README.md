# Calibration workspace

This directory holds non-secret calibration scaffolding: fixture and
expectation formats, the authoring templates, the class manifest, the runner
configuration, and generated reports that are safe to commit. The runner
implementation lives in the backend `calibration` module
(`backend/src/groundwork/calibration/`).

**Held-out calibration fixtures are never stored here, in this repository, or
in any agent workspace** (spec §10.11). Do not look for them, ask for them, or
tune prompts against them. The manifest records only the held-out fixture's ID
and class.

**Authorship and acceptance.** The board owns the fixture set and its
acceptance (spec §10.11). The technical lead or implementing agents may draft
the human-readable fixtures; drafts are non-authoritative until the board
records either a review of the drafted content, which preserves the `verified`
path, or acceptance of agent-authored fixtures without review, which caps the
set at `unverified` and is recorded in the calibration report and the
verified-model registry notes. The judge model is never used to generate
fixtures. If the board does not author a held-out fixture, the calibration
report must state that no independent held-out fixture was used and that the
result is `unverified`.

## Authoring kit (Milestone 0)

- `authoring.md` — the human-readable fixture format, proposed for board
  approval, and the mechanical conversion rules.
- `fixtures/url_shortener/manifest.md` — the URL Shortener class matrix, the
  version references, and the required aggregate ordering. `us_adversarial` is
  held out by default; move that entry if the board prefers another class.
- `templates/<class>/fixture.md` and `templates/<class>/expectations.md` —
  empty templates for each required class. Copy a pair into
  `fixtures/url_shortener/<fixture_id>/` and replace the placeholders.
- `generated/` — local converter output; ignored by Git.

Commands (no provider calls are made):

```
make calibration ARGS="validate"
make calibration ARGS="convert --out calibration/generated"
make calibration-check
```

The validator reports line-addressed errors for missing sections, missing or
unknown columns, unknown bullets, bad enum values, and expectation evidence
that does not resolve. Missing non-held-out fixtures are warnings while
authoring; add `--require-complete` for the acceptance run.

## Local counters (Milestone 1)

Tier-1/tier-2 rejection counts by stable rule ID and pre-parse normalization
counts per operation are persisted in the `validation_rule_counts` table, so
they survive a restart. The retrieval surface is read-only and counts only; it
never returns a rule message, prompt, candidate text, provider payload, or
credential (spec §10.1, §10.10).

```
make counters
# or, equivalently:
uv run calibration counters
```

The JSON has the form:

```json
{
  "format": "groundwork.counters.v1",
  "rejections": {"tier2.verdict_vocabulary": 2},
  "normalization": {"answer_clarification": 1},
  "ignored_entries": 0
}
```

## Interviewer conformance run (Milestone 1)

The small URL Shortener interviewer conformance runner generates probes and
follow-ups through the real gateway over the walkthrough-derived `us_strong`
fixture, then applies the deterministic tier-2 lint. It writes a versioned JSON
and Markdown report under `calibration/reports/` with the provider, model,
capability tier, prompt/schema/rule-set versions, call counts, per-rule tier-2
rejection counts, per-operation pre-parse normalization counts, and tier-2
false-positive and false-negative rates measured separately on a small labeled
accept/reject set (spec §10.11, §16.1). Tier-1 structural failures are reported
in a separate bucket and never inflate the tier-2 rejection rate: only outputs
that pass tier-1 count as tier-2 decisions, and when none do the tier-2 rate is
reported as not measured (`null`). Labeled rule-ID matches are reported
separately as informational, while the FP/FN rates stay decision-level
(accept/reject).

```
make conformance
# or, equivalently:
uv run calibration conformance --out calibration/reports
```

The command reads the active provider/model and the provider key the same way
`make smoke-deep-dive` does, and exits with a clear, non-secret message when no
key is configured. The product configuration resolves `reasoning_effort` and
`max_output_tokens` from the model registry through the gateway's shared helper.
`--reasoning-effort` is a measurement-only override that is useful for a model
whose registry entry sends no effort; with `deepseek-flash` it does not change
the request, because the registry already records `high` and LiteLLM's DeepSeek
mapping only toggles thinking on for any non-`none` value. The report records
the effective effort, output budget, and a call-shape note. **Real provider
calls stay out of CI.** CI exercises the same runner against a canned transport
(`backend/tests/calibration/test_conformance.py`) and validates the report
schema and accounting offline.

Inputs and outputs:

- `conformance/url_shortener/scenarios.json` — scripted candidate answers seeded
  from `docs/walkthrough/`; each generates one probe and one follow-up.
- `conformance/url_shortener/labeled.json` — the small labeled tier-2
  accept/reject set used for the false-positive and false-negative rates.
- `reports/` — report output. A report cited by the verified-model registry or
  a document is committed as evidence; other local runs may stay untracked.

## Judge calibration run (Milestone 2)

The judge calibration runner calls the real headless judge over the URL
Shortener fixtures, N = 5 times per fixture by default, and computes the
spec §10.11 metrics: ordering, agreement, stability, evidence integrity
(including anchoring-discard and normalization-rescue shares), evidence support,
and injection resistance where an adversarial fixture is present. It writes a
versioned JSON and Markdown report under `calibration/reports/`.

```
make calibration-judge
# pin the model for one run; the model registry supplies effort and output budget
make calibration-judge ARGS="--provider deepseek --model deepseek-flash --runs 5"
# or, equivalently:
uv run calibration judge --runs 5 --out calibration/reports
# calibration-only output-budget override for a comparison run
make calibration-judge ARGS="--provider deepseek --model deepseek-flash --judge-max-output-tokens 32768 --runs 5"
```

`--judge-max-output-tokens` overrides the registry output budget for a
comparison run. `--reasoning-effort {low,high,max}` overrides the registry
effort and is useful for a model whose registry entry sends no effort; for
DeepSeek, LiteLLM turns any non-`none` value into the same thinking-enabled
request, so it is not a meaningful comparison lever for `deepseek-flash`.
Without overrides, the same model-level policy used by every product operation
applies, including headroom for thinking tokens; the report records both
effective values.

The command reads the active provider/model and key the same way the smoke and
conformance commands do, and exits with a clear, non-secret message when no key
is configured. **Real provider calls stay out of CI.** CI exercises the runner
against a canned transport (`backend/tests/calibration/test_judge_calibration.py`)
and validates the fixture and report schemas offline.

Registry and basis:

- `backend/src/groundwork/calibration/data/verified_models.json` — the checked-in
  verified-model registry. Evaluation resolves `calibration_status` by exact
  `(provider, model, judge-prompt version, rubric id, rubric version)` lookup.
- The URL Shortener and Real-Time Chat fixture sets are `board_reviewed`; both
  acceptance runs used an owner-supplied held-out fixture and remain
  `unverified` under the owner's recorded decision. See
  `docs/judge-calibration.md`.
- `--held-out-dir PATH` runs a board-held-out fixture kept outside the repository.
- `--evidence-support PATH` supplies aggregate human spot-check counts, so the
  report never contains evidence text.

`make calibration-check` also validates the registry schema offline.

## Acceptance basis and the verified label

`docs/judge-calibration.md` owns the full wording. In short:

- **Current basis.** The URL Shortener and Real-Time Chat fixture sets were
  board-reviewed on 2026-12-29, and each acceptance run used an owner-supplied
  independent held-out adversarial fixture. URL Shortener passed every
  automated gate except stability; Real-Time Chat also failed ordering and
  agreement through one incomplete run and failed stability. The product owner
  recorded the explicit decision to proceed with the default
  `deepseek/deepseek-flash` combination labeled `unverified`, satisfying the
  Milestone 2 exit clause; no combination is listed as `verified`.
- **What `verified` claims.** For one exact `(provider, model, judge-prompt,
  rubric)` combination, that it met the §10.11 gates on a small board-reviewed
  set that included an independent held-out fixture, measured through the real
  provider.
- **What it does not claim.** Accuracy in general, freedom from bias outside the
  small fixture set, or third-party/independent review. The set has one fixture
  per class; a pass is evidence against noise and conformity bias, not a quality
  guarantee. The held-out fixture guards against agent overfitting, not owner
  tuning when the board also writes the rubric and prompt.
- **How to earn it.** The board reviews the fixture content and expectations (or
  authors them), supplies a held-out fixture kept outside the repository and
  every agent workspace, and a real-provider calibration run over the reviewed
  set plus that fixture meets every blocking gate and writes a linked report; the
  registry then gains a `verified` entry with a board-reviewed basis,
  `held_out_fixture_used: true`, and the report link. Any later change to the
  prompt, rubric, evaluation schema, projection version, excerpt normalization,
  or default model requires re-running calibration.
