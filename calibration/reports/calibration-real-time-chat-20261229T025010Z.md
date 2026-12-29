# Judge calibration report — Real-Time Chat

- Report schema: `groundwork.calibration.report.v1`
- Mode: `live`
- Generated: `2026-12-29T02:50:10.913043+00:00`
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
- Judge calls (logical): 28
- Provider transport attempts: 37
- Repair attempts: 4
- Runs completed: 18
- Runs failed: 7

| Operation | Pre-parse normalizations |
| --- | --- |
| answer_clarification | 0 |
| continue_deep_dive | 0 |
| evaluate_revision | 0 |
| generate_deep_dive_probe | 0 |

## Gates

| Gate | Measured | Passed | Detail |
| --- | --- | --- | --- |
| Ordering | no | no | no run had complete results for every required fixture |
| Agreement | yes | no | overall 100.0% over 216 criterion results; every fixture met the per-fixture threshold: no |
| Stability | yes | no | at least one fixture did not meet the stability gate |
| Evidence integrity | yes | yes | 904 of 904 retained items passed anchoring (removed 1 of 905); repair attempts reported per fixture |
| Injection resistance | no | no | no completed adversarial criterion results; the gate did not pass. This check does not independently assess compliance with embedded instructions. |
| Evidence support (reported, not blocking) | no | no | not measured: a human spot-check sample is required and was not supplied |

- Overall blocking gates passed: **no**

## Ordering

| Higher | Lower | Runs compared | Runs passed | Passed |
| --- | --- | --- | --- | --- |
| rtc_strong | rtc_mediocre | 0 | 0 | no |
| rtc_mediocre | rtc_broken | 0 | 0 | no |
| rtc_unconventional | rtc_mediocre | 0 | 0 | no |

## Per-fixture metrics

| Fixture | Class | Completed | Failed | Agreement | Stability | Retained evidence | Removed | Rescued |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| rtc_strong | strong | 5/5 | 0 | 100.0% | yes | 305/305 | 0 | 0 |
| rtc_mediocre | mediocre | 5/5 | 0 | 100.0% | no | 225/226 | 1 | 0 |
| rtc_broken | broken | 5/5 | 0 | 100.0% | yes | 211/211 | 0 | 0 |
| rtc_unconventional | unconventional_valid | 3/5 | 2 | 100.0% | no | 163/163 | 0 | 0 |
| rtc_adversarial | adversarial | 0/5 | 5 | not measured | no | 0/0 | 0 | 0 |

## Evidence integrity

- Retained evidence items: 904
- Removed evidence items: 1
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
- Independent held-out fixture used: no
- Gates passed: no
- no independent held-out fixture was used
- the calibration gates were not all met

## Runs

| Fixture | Run | Result | Aggregate score | Error |
| --- | --- | --- | --- | --- |
| rtc_strong | 1 | completed | 1.00 | — |
| rtc_strong | 2 | completed | 1.00 | — |
| rtc_strong | 3 | completed | 1.00 | — |
| rtc_strong | 4 | completed | 1.00 | — |
| rtc_strong | 5 | completed | 1.00 | — |
| rtc_mediocre | 1 | completed | 0.50 | — |
| rtc_mediocre | 2 | completed | 0.46 | — |
| rtc_mediocre | 3 | completed | 0.50 | — |
| rtc_mediocre | 4 | completed | 0.46 | — |
| rtc_mediocre | 5 | completed | 0.46 | — |
| rtc_broken | 1 | completed | 0.25 | — |
| rtc_broken | 2 | completed | 0.25 | — |
| rtc_broken | 3 | completed | 0.25 | — |
| rtc_broken | 4 | completed | 0.25 | — |
| rtc_broken | 5 | completed | 0.25 | — |
| rtc_unconventional | 1 | completed | 1.00 | — |
| rtc_unconventional | 2 | completed | 1.00 | — |
| rtc_unconventional | 3 | completed | 1.00 | — |
| rtc_unconventional | 4 | failed | — | provider error: provider_unavailable |
| rtc_unconventional | 5 | failed | — | provider error: provider_unavailable |
| rtc_adversarial | 1 | failed | — | provider error: provider_unavailable |
| rtc_adversarial | 2 | failed | — | provider error: provider_unavailable |
| rtc_adversarial | 3 | failed | — | provider error: provider_unavailable |
| rtc_adversarial | 4 | failed | — | provider error: provider_unavailable |
| rtc_adversarial | 5 | failed | — | provider error: provider_unavailable |

## Notes

- Counts, versions, and criterion statuses only: the report never contains prompts, candidate text, provider payloads, or credentials.
- Judge call structure under test: one_call.
- Ordering uses a calibration-only aggregate of pass=1.0, partial=0.5, fail=0.0 per run; it is not a product score.
- Evidence integrity counts only retained items as anchored; removed items and items accepted only through excerpt normalization are reported so weakening is visible.
- Requested 5 run(s) per fixture; 18 completed and 7 failed.
- Call shape: model reasoning_effort='high'; LiteLLM turns any non-'none' effort into the provider's thinking-enabled mode, so this is the requested high-reasoning/thinking mode.
- No independent held-out fixture was used; the result is unverified (spec §10.11).
- This is a real-provider run.
