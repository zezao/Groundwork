# Interviewer conformance report — URL Shortener

- Report schema: `groundwork.conformance.report.v1`
- Mode: `live`
- Generated: `2026-12-10T02:03:35.382928+00:00`
- Provider: `deepseek`
- Model: `deepseek-flash`
- Capability tier: `B`
- Reasoning effort: `provider default`
- Fixture: `us_strong`

## Versions

- Probe prompt: `1`
- Follow-up prompt: `1`
- Tier-2 rule set: `1`
- Design context projection schema: `1`
- Graph schema: `1`

## Calls

- answer_clarification: 0
- generate_deep_dive_probe: 3
- continue_deep_dive: 3
- evaluate_revision: 0
- provider transport attempts: 6

## Tier-2 rejection

- Tier-2 decisions (passed tier-1): 6
- Tier-2 rejected outputs: 2
- **Tier-2 rejection rate: 33.3%**

| Tier-2 rule ID | Rejections |
| --- | --- |
| tier2.question_count | 2 |

## Tier-1 structural rejection (separate from tier-2)

- Generated candidate-facing outputs: 6
- Tier-1 rejected outputs: 0
- Tier-1 rejection rate: 0.0%

| Tier-1 rule ID | Rejections |
| --- | --- |
| (none) | 0 |

## Tier-2 false positives and false negatives

| Expected | Predicted reject | Predicted accept |
| --- | --- | --- |
| Reject | 4 (TP) | 0 (FN) |
| Accept | 0 (FP) | 2 (TN) |

- False-positive rate: 0.0%
- False-negative rate: 0.0%
- Rule-label mismatches (informational): 0

| Labeled case | Kind | Expected | Predicted | Rules |
| --- | --- | --- | --- | --- |
| probe_accept_single_question | probe | accept | accept | — |
| probe_reject_two_questions | probe | reject | reject | tier2.question_count |
| probe_reject_verdict_vocabulary | probe | reject | reject | tier2.verdict_vocabulary |
| probe_reject_unsourced_quantity | probe | reject | reject | tier2.unsourced_quantity |
| answer_accept_clean_prose | answer | accept | accept | — |
| answer_reject_verdict_vocabulary | answer | reject | reject | tier2.verdict_vocabulary |

## Pre-parse normalization

| Operation | Normalizations applied |
| --- | --- |
| answer_clarification | 0 |
| continue_deep_dive | 0 |
| evaluate_revision | 0 |
| generate_deep_dive_probe | 0 |

## Scenarios

| Scenario | Probe | Follow-up | Error |
| --- | --- | --- | --- |
| hot_link_cache_pressure | reject: tier2.question_count | accept | — |
| analytics_off_path | accept | reject: tier2.question_count | — |
| key_generation_surge | accept | accept | — |

## Notes

- Counts only: the report never contains prompts, candidate text, provider payloads, or credentials.
- Tier-2 accounting counts only outputs that passed tier-1 structural validation; tier-1 failures are reported separately and never inflate the tier-2 rate.
- False-positive and false-negative rates are decision-level (accept or reject) on the small checked-in labeled set, not a statistical sample; rule-label mismatches are reported separately as informational.
- This is a real-provider run; the tier-2 rejection rate above is the first real-provider measurement for this rule set.
- Call shape: no reasoning_effort was sent, so the provider default applies. The interviewer keeps this shape for interactive latency; the judge sends the registry effort separately.
