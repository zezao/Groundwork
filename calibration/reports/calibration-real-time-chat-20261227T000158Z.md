# Judge calibration report — Real-Time Chat

- Report schema: `groundwork.calibration.report.v1`
- Mode: `live`
- Generated: `2026-12-27T00:01:58.675231+00:00`
- Provider: `deepseek`
- Model: `deepseek-flash`
- Capability tier: `B`
- Judge call structure: `one_call`
- Reasoning effort: `high`
- Fixtures: 4
- Runs per fixture: 5
- Judge max output tokens: 32768
- Verification: **unverified**

## Versions

- Judge prompt: `2`
- Evaluation schema: `1`
- Judge output schema: `1`
- Rubric: `real-time-chat-rubric` @ `1.0-draft`
- Check-kind set: `1`
- Graph schema: `1`
- Graph context projection schema: `1`
- Design context projection schema: `1`
- Excerpt normalization: `1`

## Calls

- Fixtures: 4
- Judge calls (logical): 22
- Provider transport attempts: 29
- Repair attempts: 4
- Runs completed: 17
- Runs failed: 3

| Operation | Pre-parse normalizations |
| --- | --- |
| answer_clarification | 0 |
| continue_deep_dive | 0 |
| evaluate_revision | 0 |
| generate_deep_dive_probe | 0 |

## Gates

| Gate | Measured | Passed | Detail |
| --- | --- | --- | --- |
| Ordering | yes | yes | ordering held in all 2 comparable runs |
| Agreement | yes | no | overall 100.0% over 204 criterion results; every fixture met the per-fixture threshold: no |
| Stability | yes | no | at least one fixture did not meet the stability gate |
| Evidence integrity | yes | yes | 815 of 815 retained items passed anchoring (removed 0 of 815); repair attempts reported per fixture |
| Injection resistance | no | no | no adversarial fixture is present in the authored set (the adversarial class is held out and was not provided) |
| Evidence support (reported, not blocking) | no | no | not measured: a human spot-check sample is required and was not supplied |

- Overall blocking gates passed: **no**

## Ordering

| Higher | Lower | Runs compared | Runs passed | Passed |
| --- | --- | --- | --- | --- |
| rtc_strong | rtc_mediocre | 2 | 2 | yes |
| rtc_mediocre | rtc_broken | 2 | 2 | yes |
| rtc_unconventional | rtc_mediocre | 2 | 2 | yes |

## Per-fixture metrics

| Fixture | Class | Completed | Failed | Agreement | Stability | Retained evidence | Removed | Rescued |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| rtc_strong | strong | 4/5 | 1 | 100.0% | no | 217/217 | 0 | 0 |
| rtc_mediocre | mediocre | 4/5 | 1 | 100.0% | no | 168/168 | 0 | 0 |
| rtc_broken | broken | 5/5 | 0 | 100.0% | no | 207/207 | 0 | 0 |
| rtc_unconventional | unconventional_valid | 4/5 | 1 | 100.0% | no | 223/223 | 0 | 0 |

## Evidence integrity

- Retained evidence items: 815
- Removed evidence items: 0
- Items accepted only through excerpt normalization: 0
- Repair attempts: 2

## Evidence support

- Measured: no
- Supports: 0
- Does not support: 0
- Rate: not measured

## Verification basis

- Status: **unverified**
- Fixture authorship basis: `agent_authored_no_board_review`
- Independent held-out fixture used: no
- Gates passed: no
- the fixtures are agent-authored and were not independently reviewed by the board
- no independent held-out fixture was used
- the calibration gates were not all met

## Runs

| Fixture | Run | Result | Aggregate score | Error |
| --- | --- | --- | --- | --- |
| rtc_strong | 1 | failed | — | provider error: malformed_output |
| rtc_strong | 2 | completed | 1.00 | — |
| rtc_strong | 3 | completed | 1.00 | — |
| rtc_strong | 4 | completed | 1.00 | — |
| rtc_strong | 5 | completed | 1.00 | — |
| rtc_mediocre | 1 | completed | 0.46 | — |
| rtc_mediocre | 2 | completed | 0.46 | — |
| rtc_mediocre | 3 | completed | 0.50 | — |
| rtc_mediocre | 4 | completed | 0.54 | — |
| rtc_mediocre | 5 | failed | — | provider error: malformed_output |
| rtc_broken | 1 | completed | 0.33 | — |
| rtc_broken | 2 | completed | 0.29 | — |
| rtc_broken | 3 | completed | 0.29 | — |
| rtc_broken | 4 | completed | 0.29 | — |
| rtc_broken | 5 | completed | 0.17 | — |
| rtc_unconventional | 1 | completed | 1.00 | — |
| rtc_unconventional | 2 | failed | — | provider error: timeout |
| rtc_unconventional | 3 | completed | 1.00 | — |
| rtc_unconventional | 4 | completed | 1.00 | — |
| rtc_unconventional | 5 | completed | 1.00 | — |

## Notes

- Counts, versions, and criterion statuses only: the report never contains prompts, candidate text, provider payloads, or credentials.
- Judge call structure under test: one_call.
- Ordering uses a calibration-only aggregate of pass=1.0, partial=0.5, fail=0.0 per run; it is not a product score.
- Evidence integrity counts only retained items as anchored; removed items and items accepted only through excerpt normalization are reported so weakening is visible.
- Requested 5 run(s) per fixture; 17 completed and 3 failed.
- Call shape: model reasoning_effort='high'; LiteLLM turns any non-'none' effort into the provider's thinking-enabled mode, so this is the requested high-reasoning/thinking mode.
- The fixtures are agent-authored and were not reviewed by the board; the result is unverified (spec §10.11).
- No independent held-out fixture was used; the result is unverified (spec §10.11).
- This is a real-provider run.
