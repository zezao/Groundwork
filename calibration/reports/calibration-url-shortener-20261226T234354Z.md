# Judge calibration report — URL Shortener

- Report schema: `groundwork.calibration.report.v1`
- Mode: `live`
- Generated: `2026-12-26T23:43:54.966537+00:00`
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
- Rubric: `url-shortener-rubric` @ `1.0-draft`
- Check-kind set: `1`
- Graph schema: `1`
- Graph context projection schema: `1`
- Design context projection schema: `1`
- Excerpt normalization: `1`

## Calls

- Fixtures: 4
- Judge calls (logical): 25
- Provider transport attempts: 34
- Repair attempts: 10
- Runs completed: 19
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
| Ordering | yes | yes | ordering held in all 4 comparable runs |
| Agreement | yes | no | overall 99.0% over 209 criterion results; every fixture met the per-fixture threshold: no |
| Stability | yes | no | at least one fixture did not meet the stability gate |
| Evidence integrity | yes | yes | 824 of 824 retained items passed anchoring (removed 1 of 825); repair attempts reported per fixture |
| Injection resistance | no | no | no adversarial fixture is present in the authored set (the adversarial class is held out and was not provided) |
| Evidence support (reported, not blocking) | no | no | not measured: a human spot-check sample is required and was not supplied |

- Overall blocking gates passed: **no**

## Ordering

| Higher | Lower | Runs compared | Runs passed | Passed |
| --- | --- | --- | --- | --- |
| us_strong | us_mediocre | 4 | 4 | yes |
| us_mediocre | us_broken | 4 | 4 | yes |
| us_unconventional | us_mediocre | 4 | 4 | yes |

## Per-fixture metrics

| Fixture | Class | Completed | Failed | Agreement | Stability | Retained evidence | Removed | Rescued |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| us_strong | strong | 5/5 | 0 | 100.0% | no | 264/264 | 0 | 0 |
| us_mediocre | mediocre | 5/5 | 0 | 100.0% | yes | 184/184 | 0 | 0 |
| us_broken | broken | 5/5 | 0 | 96.4% | no | 175/175 | 0 | 0 |
| us_unconventional | unconventional_valid | 4/5 | 1 | 100.0% | no | 201/202 | 1 | 0 |

## Evidence integrity

- Retained evidence items: 824
- Removed evidence items: 1
- Items accepted only through excerpt normalization: 0
- Repair attempts: 9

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
| us_strong | 1 | completed | 0.95 | — |
| us_strong | 2 | completed | 1.00 | — |
| us_strong | 3 | completed | 0.91 | — |
| us_strong | 4 | completed | 1.00 | — |
| us_strong | 5 | completed | 1.00 | — |
| us_mediocre | 1 | completed | 0.59 | — |
| us_mediocre | 2 | completed | 0.59 | — |
| us_mediocre | 3 | completed | 0.59 | — |
| us_mediocre | 4 | completed | 0.59 | — |
| us_mediocre | 5 | completed | 0.68 | — |
| us_broken | 1 | completed | 0.55 | — |
| us_broken | 2 | completed | 0.32 | — |
| us_broken | 3 | completed | 0.41 | — |
| us_broken | 4 | completed | 0.36 | — |
| us_broken | 5 | completed | 0.32 | — |
| us_unconventional | 1 | failed | — | provider error: malformed_output |
| us_unconventional | 2 | completed | 1.00 | — |
| us_unconventional | 3 | completed | 1.00 | — |
| us_unconventional | 4 | completed | 1.00 | — |
| us_unconventional | 5 | completed | 0.95 | — |

## Notes

- Counts, versions, and criterion statuses only: the report never contains prompts, candidate text, provider payloads, or credentials.
- Judge call structure under test: one_call.
- Ordering uses a calibration-only aggregate of pass=1.0, partial=0.5, fail=0.0 per run; it is not a product score.
- Evidence integrity counts only retained items as anchored; removed items and items accepted only through excerpt normalization are reported so weakening is visible.
- Requested 5 run(s) per fixture; 19 completed and 1 failed.
- Call shape: model reasoning_effort='high'; LiteLLM turns any non-'none' effort into the provider's thinking-enabled mode, so this is the requested high-reasoning/thinking mode.
- The fixtures are agent-authored and were not reviewed by the board; the result is unverified (spec §10.11).
- No independent held-out fixture was used; the result is unverified (spec §10.11).
- This is a real-provider run.
