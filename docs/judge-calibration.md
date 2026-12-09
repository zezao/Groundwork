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
# or
uv run calibration judge --runs 5 --out calibration/reports
# reproduce the ADR 0006 comparison
uv run calibration judge --runs 5 --call-structure per_dimension
```

The command reads the active provider/model and key the same way the smoke and
conformance commands do, and exits with a clear, non-secret message when no key
is configured. **Real provider calls stay out of CI.** CI runs the same runner
against a canned transport (`backend/tests/calibration/test_judge_calibration.py`)
and validates the fixture and report schemas offline.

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
as unverified. A real-provider acceptance run and board review are required
before any entry may be marked verified. Held-out fixtures are never in this
repository or any agent workspace, and agents never tune against them.
