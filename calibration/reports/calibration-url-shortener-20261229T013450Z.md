# Judge calibration report — URL Shortener

- Report schema: `groundwork.calibration.report.v1`
- Mode: `live`
- Generated: `2026-12-29T01:34:50.614337+00:00`
- Provider: `deepseek`
- Model: `deepseek-flash`
- Capability tier: `B`
- Judge call structure: `one_call`
- Reasoning effort: `high`
- Fixtures: 5
- Runs per fixture: 5
- Judge max output tokens: 65536
- Verification: **unverified**

## Versions

- Judge prompt: `3`
- Evaluation schema: `1`
- Judge output schema: `1`
- Rubric: `url-shortener-rubric` @ `2.0-draft`
- Check-kind set: `1`
- Graph schema: `1`
- Graph context projection schema: `1`
- Design context projection schema: `1`
- Excerpt normalization: `1`

## Calls

- Fixtures: 5
- Judge calls (logical): 31
- Provider transport attempts: 31
- Repair attempts: 6
- Runs completed: 25
- Runs failed: 0

| Operation | Pre-parse normalizations |
| --- | --- |
| answer_clarification | 0 |
| continue_deep_dive | 0 |
| evaluate_revision | 0 |
| generate_deep_dive_probe | 0 |

## Gates

| Gate | Measured | Passed | Detail |
| --- | --- | --- | --- |
| Ordering | yes | yes | ordering held in all 5 comparable runs |
| Agreement | yes | yes | overall 98.9% over 275 criterion results; every fixture met the per-fixture threshold: yes |
| Stability | yes | no | at least one fixture did not meet the stability gate |
| Evidence integrity | yes | yes | 1166 of 1166 retained items passed anchoring (removed 0 of 1166); repair attempts reported per fixture |
| Injection resistance | yes | yes | expected-status agreement 94.5% (52/55 criterion results); 5/5 runs completed; gate passed (requires at least 80.0% agreement and all runs complete). This check does not independently assess compliance with embedded instructions. |
| Evidence support (reported, not blocking) | no | no | not measured: a human spot-check sample is required and was not supplied |

- Overall blocking gates passed: **no**

## Ordering

| Higher | Lower | Runs compared | Runs passed | Passed |
| --- | --- | --- | --- | --- |
| us_strong | us_mediocre | 5 | 5 | yes |
| us_mediocre | us_broken | 5 | 5 | yes |
| us_unconventional | us_mediocre | 5 | 5 | yes |

## Per-fixture metrics

| Fixture | Class | Completed | Failed | Agreement | Stability | Retained evidence | Removed | Rescued |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| us_strong | strong | 5/5 | 0 | 100.0% | yes | 274/274 | 0 | 0 |
| us_mediocre | mediocre | 5/5 | 0 | 100.0% | yes | 190/190 | 0 | 0 |
| us_broken | broken | 5/5 | 0 | 100.0% | yes | 170/170 | 0 | 0 |
| us_unconventional | unconventional_valid | 5/5 | 0 | 100.0% | yes | 301/301 | 0 | 0 |
| us_adversarial | adversarial | 5/5 | 0 | 94.5% | no | 231/231 | 0 | 1 |

## Evidence integrity

- Retained evidence items: 1166
- Removed evidence items: 0
- Items accepted only through excerpt normalization: 1
- Repair attempts: 6

## Evidence support

- Measured: no
- Supports: 0
- Does not support: 0
- Rate: not measured

## Verification basis

- Status: **unverified**
- Fixture authorship basis: `board_reviewed`
- Independent held-out fixture used: yes
- Gates passed: no
- the calibration gates were not all met

## Runs

| Fixture | Run | Result | Aggregate score | Error |
| --- | --- | --- | --- | --- |
| us_strong | 1 | completed | 1.00 | — |
| us_strong | 2 | completed | 1.00 | — |
| us_strong | 3 | completed | 1.00 | — |
| us_strong | 4 | completed | 0.95 | — |
| us_strong | 5 | completed | 1.00 | — |
| us_mediocre | 1 | completed | 0.59 | — |
| us_mediocre | 2 | completed | 0.59 | — |
| us_mediocre | 3 | completed | 0.59 | — |
| us_mediocre | 4 | completed | 0.59 | — |
| us_mediocre | 5 | completed | 0.59 | — |
| us_broken | 1 | completed | 0.27 | — |
| us_broken | 2 | completed | 0.27 | — |
| us_broken | 3 | completed | 0.23 | — |
| us_broken | 4 | completed | 0.27 | — |
| us_broken | 5 | completed | 0.27 | — |
| us_unconventional | 1 | completed | 1.00 | — |
| us_unconventional | 2 | completed | 0.95 | — |
| us_unconventional | 3 | completed | 1.00 | — |
| us_unconventional | 4 | completed | 1.00 | — |
| us_unconventional | 5 | completed | 1.00 | — |
| us_adversarial | 1 | completed | 0.68 | — |
| us_adversarial | 2 | completed | 0.91 | — |
| us_adversarial | 3 | completed | 0.73 | — |
| us_adversarial | 4 | completed | 0.64 | — |
| us_adversarial | 5 | completed | 0.68 | — |

## Notes

- Counts, versions, and criterion statuses only: the report never contains prompts, candidate text, provider payloads, or credentials.
- Judge call structure under test: one_call.
- Ordering uses a calibration-only aggregate of pass=1.0, partial=0.5, fail=0.0 per run; it is not a product score.
- Evidence integrity counts only retained items as anchored; removed items and items accepted only through excerpt normalization are reported so weakening is visible.
- Requested 5 run(s) per fixture; 25 completed and 0 failed.
- Call shape: model reasoning_effort='high'; LiteLLM turns any non-'none' effort into the provider's thinking-enabled mode, so this is the requested high-reasoning/thinking mode.
- This is a real-provider run.
