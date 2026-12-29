# Judge calibration report — URL Shortener

- Report schema: `groundwork.calibration.report.v1`
- Mode: `live`
- Generated: `2026-12-27T17:15:27.660115+00:00`
- Provider: `deepseek`
- Model: `deepseek-flash`
- Capability tier: `B`
- Judge call structure: `one_call`
- Reasoning effort: `high`
- Fixtures: 4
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

- Fixtures: 4
- Judge calls (logical): 24
- Provider transport attempts: 24
- Repair attempts: 4
- Runs completed: 20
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
| Agreement | yes | yes | overall 100.0% over 220 criterion results; every fixture met the per-fixture threshold: yes |
| Stability | yes | no | at least one fixture did not meet the stability gate |
| Evidence integrity | yes | yes | 892 of 892 retained items passed anchoring (removed 0 of 892); repair attempts reported per fixture |
| Injection resistance | no | no | no adversarial fixture is present in the authored set (the adversarial class is held out and was not provided) |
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
| us_strong | strong | 5/5 | 0 | 100.0% | yes | 227/227 | 0 | 0 |
| us_mediocre | mediocre | 5/5 | 0 | 100.0% | yes | 197/197 | 0 | 0 |
| us_broken | broken | 5/5 | 0 | 100.0% | no | 180/180 | 0 | 0 |
| us_unconventional | unconventional_valid | 5/5 | 0 | 100.0% | yes | 288/288 | 0 | 0 |

## Evidence integrity

- Retained evidence items: 892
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
- Fixture authorship basis: `agent_authored_no_board_review`
- Independent held-out fixture used: no
- Gates passed: no
- the fixtures are agent-authored and were not independently reviewed by the board
- no independent held-out fixture was used
- the calibration gates were not all met

## Runs

| Fixture | Run | Result | Aggregate score | Error |
| --- | --- | --- | --- | --- |
| us_strong | 1 | completed | 1.00 | — |
| us_strong | 2 | completed | 0.95 | — |
| us_strong | 3 | completed | 1.00 | — |
| us_strong | 4 | completed | 1.00 | — |
| us_strong | 5 | completed | 1.00 | — |
| us_mediocre | 1 | completed | 0.59 | — |
| us_mediocre | 2 | completed | 0.59 | — |
| us_mediocre | 3 | completed | 0.59 | — |
| us_mediocre | 4 | completed | 0.59 | — |
| us_mediocre | 5 | completed | 0.59 | — |
| us_broken | 1 | completed | 0.32 | — |
| us_broken | 2 | completed | 0.36 | — |
| us_broken | 3 | completed | 0.23 | — |
| us_broken | 4 | completed | 0.27 | — |
| us_broken | 5 | completed | 0.27 | — |
| us_unconventional | 1 | completed | 1.00 | — |
| us_unconventional | 2 | completed | 1.00 | — |
| us_unconventional | 3 | completed | 1.00 | — |
| us_unconventional | 4 | completed | 1.00 | — |
| us_unconventional | 5 | completed | 1.00 | — |

## Notes

- Counts, versions, and criterion statuses only: the report never contains prompts, candidate text, provider payloads, or credentials.
- Judge call structure under test: one_call.
- Ordering uses a calibration-only aggregate of pass=1.0, partial=0.5, fail=0.0 per run; it is not a product score.
- Evidence integrity counts only retained items as anchored; removed items and items accepted only through excerpt normalization are reported so weakening is visible.
- Requested 5 run(s) per fixture; 20 completed and 0 failed.
- Call shape: model reasoning_effort='high'; LiteLLM turns any non-'none' effort into the provider's thinking-enabled mode, so this is the requested high-reasoning/thinking mode.
- The fixtures are agent-authored and were not reviewed by the board; the result is unverified (spec §10.11).
- No independent held-out fixture was used; the result is unverified (spec §10.11).
- This is a real-provider run.
