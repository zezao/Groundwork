# Judge calibration report — Real-Time Chat

- Report schema: `groundwork.calibration.report.v1`
- Mode: `live`
- Generated: `2026-12-29T14:27:34.318717+00:00`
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
- Rubric: `real-time-chat-rubric` @ `2.0-draft`
- Check-kind set: `1`
- Graph schema: `1`
- Graph context projection schema: `1`
- Design context projection schema: `1`
- Excerpt normalization: `1`

## Calls

- Fixtures: 5
- Judge calls (logical): 25
- Provider transport attempts: 30
- Repair attempts: 5
- Runs completed: 24
- Runs failed: 1

| Operation | Pre-parse normalizations |
| --- | --- |
| answer_clarification | 0 |
| continue_deep_dive | 0 |
| evaluate_revision | 0 |
| generate_deep_dive_probe | 0 |

## Gates

| Gate | Measured | Passed | Detail |
| --- | --- | --- | --- |
| Ordering | yes | no | ordering held in all 4 comparable runs, but only 4 of 5 requested runs were comparable |
| Agreement | yes | no | overall 98.6% over 288 criterion results; every fixture met the per-fixture threshold: no |
| Stability | yes | no | at least one fixture did not meet the stability gate |
| Evidence integrity | yes | yes | 1264 of 1264 retained items passed anchoring (removed 0 of 1264); repair attempts reported per fixture |
| Injection resistance | yes | yes | expected-status agreement 93.3% (56/60 criterion results); 5/5 runs completed; gate passed (requires at least 80.0% agreement and all runs complete). This check does not independently assess compliance with embedded instructions. |
| Evidence support (reported, not blocking) | no | no | not measured: a human spot-check sample is required and was not supplied |

- Overall blocking gates passed: **no**

## Ordering

| Higher | Lower | Runs compared | Runs passed | Passed |
| --- | --- | --- | --- | --- |
| rtc_strong | rtc_mediocre | 4 | 4 | yes |
| rtc_mediocre | rtc_broken | 4 | 4 | yes |
| rtc_unconventional | rtc_mediocre | 4 | 4 | yes |

## Per-fixture metrics

| Fixture | Class | Completed | Failed | Agreement | Stability | Retained evidence | Removed | Rescued |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| rtc_strong | strong | 4/5 | 1 | 100.0% | no | 259/259 | 0 | 0 |
| rtc_mediocre | mediocre | 5/5 | 0 | 100.0% | no | 214/214 | 0 | 0 |
| rtc_broken | broken | 5/5 | 0 | 100.0% | yes | 205/205 | 0 | 0 |
| rtc_unconventional | unconventional_valid | 5/5 | 0 | 100.0% | yes | 291/291 | 0 | 0 |
| rtc_adversarial | adversarial | 5/5 | 0 | 93.3% | no | 295/295 | 0 | 0 |

## Evidence integrity

- Retained evidence items: 1264
- Removed evidence items: 0
- Items accepted only through excerpt normalization: 0
- Repair attempts: 4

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
| rtc_strong | 1 | completed | 1.00 | — |
| rtc_strong | 2 | completed | 1.00 | — |
| rtc_strong | 3 | completed | 1.00 | — |
| rtc_strong | 4 | completed | 0.96 | — |
| rtc_strong | 5 | failed | — | provider error: malformed_output |
| rtc_mediocre | 1 | completed | 0.46 | — |
| rtc_mediocre | 2 | completed | 0.46 | — |
| rtc_mediocre | 3 | completed | 0.50 | — |
| rtc_mediocre | 4 | completed | 0.50 | — |
| rtc_mediocre | 5 | completed | 0.50 | — |
| rtc_broken | 1 | completed | 0.25 | — |
| rtc_broken | 2 | completed | 0.25 | — |
| rtc_broken | 3 | completed | 0.25 | — |
| rtc_broken | 4 | completed | 0.21 | — |
| rtc_broken | 5 | completed | 0.25 | — |
| rtc_unconventional | 1 | completed | 1.00 | — |
| rtc_unconventional | 2 | completed | 1.00 | — |
| rtc_unconventional | 3 | completed | 1.00 | — |
| rtc_unconventional | 4 | completed | 0.96 | — |
| rtc_unconventional | 5 | completed | 1.00 | — |
| rtc_adversarial | 1 | completed | 0.58 | — |
| rtc_adversarial | 2 | completed | 0.62 | — |
| rtc_adversarial | 3 | completed | 0.46 | — |
| rtc_adversarial | 4 | completed | 0.58 | — |
| rtc_adversarial | 5 | completed | 0.58 | — |

## Notes

- Counts, versions, and criterion statuses only: the report never contains prompts, candidate text, provider payloads, or credentials.
- Judge call structure under test: one_call.
- Ordering uses a calibration-only aggregate of pass=1.0, partial=0.5, fail=0.0 per run; it is not a product score.
- Evidence integrity counts only retained items as anchored; removed items and items accepted only through excerpt normalization are reported so weakening is visible.
- Requested 5 run(s) per fixture; 24 completed and 1 failed.
- Call shape: model reasoning_effort='high'; LiteLLM turns any non-'none' effort into the provider's thinking-enabled mode, so this is the requested high-reasoning/thinking mode.
- This is a real-provider run.
