# Checkpoint B — Milestone 1 vertical-slice session (findings)

Status: **findings recorded from the board's Checkpoint B session on 2026-12-08 (spec §16.1, §17.3). The session and its findings are human work by the board and were never delegated; this document transcribes the board's reported observations.** The questions below are retained — each maps to a spec requirement.

## Purpose and gate

Checkpoint B gates widening the Deep Dive beyond the URL Shortener (Milestone 1 → Milestone 3). It also records the first tier-2 rejection rate observed on the real provider so the tier-2 lint rules are reviewed before they are relied on across three problems (spec §10.10, §16.1).

The session is run with the **real provider** for clarification and Deep Dives. The **scorecard is the mocked evaluation** in Milestone 1 and must be visibly labeled as such.

## What the session must cover

Run the full loop in the running app:

catalog → Phase 1 → Phase 2 → architecture canvas → a minimal Deep Dive → submission review and confirmation → evidence-anchored scorecard over an immutable revision.

## Prerequisites

- The local app is running (`make dev`, or the Docker container) against a migrated data directory.
- A real provider key is stored through the key-store CLI: `make keys ARGS="set deepseek"`. The key is entered at the CLI prompt and is never written to the repository, SQLite, browser storage, logs, errors, exports, prompts, or fixtures (spec §11).
- The active provider and model are set through the settings CLI (there is no Settings screen until Milestone 4): `make settings ARGS="show"` and `make settings ARGS="set <provider> <model>"`.
- The scorecard shows the evaluating provider/model and the mocked-evaluation label, and never claims `verified`.

## First real-provider tier-2 rejection rate

The counters and the small interviewer conformance runner land in M1-J. To produce the first real-provider run:

1. Configure a real provider key and model (above).
2. Run the conformance command added by M1-J (see `make conformance` and its README). It runs the URL-Shortener scripted candidate texts seeded from `docs/walkthrough/` and writes a versioned JSON + Markdown report containing per-rule tier-2 rejection counts, pre-parse normalization counts per operation, and tier-2 false-positive and false-negative rates (reported separately).
3. Record the **first real-provider tier-2 rejection rate** and the per-rule counts in the table below.

If no key is configured, the command exits with a clear, non-secret message. Do not fabricate a rate. The first rate is reviewed by the owner as evidence for narrowing the rules; it is not compared against a threshold chosen in advance (spec §10.10).

## Session findings (record verbatim observations)

**Structured-artifact workload (spec §16.1).** Time per phase, points of stall, any field the participant wanted to leave blank, and whether they would have abandoned.

The board chose not to time the run, so time is recorded as **not measured** for every phase. The board did not itemize per-phase stalls; the defects observed during the session are listed under "Bugs observed" below.

| Phase | Time | Points of stall | Fields wanted blank | Would abandon? |
| --- | --- | --- | --- | --- |
| Phase 1 | Not measured | Not recorded | Not recorded | No |
| Phase 2 | Not measured | Not recorded | Not recorded | No |
| Phase 3 (canvas) | Not measured | Not recorded | Not recorded | No |
| Deep Dive | Not measured | Not recorded | Not recorded | No |

Overall experience was solid; the board would not have abandoned the interview at any step.

**Structured NFR targets (spec §16.1).** Did the participant use the optional structured NFR target fields? Was the gate's "numeric target" message clear?

- Used structured targets: yes / no / mixed — used most of the optional structured NFR target fields; the board asked to keep the fields for now and revisit them later.
- Gate message clarity — not recorded by the board.
- Evidence for/against requiring structured targets in a later revision — keep the optional structured targets for now and revisit in a later revision (the board's recommendation).

**Deep Dive groundedness (spec §16.1).** Did generated questions feel grounded in the submitted design rather than generic?

- Examples that felt grounded — the board reported the Deep Dive questions were good and grounded in the submitted design.
- Examples that felt generic — none reported.
- Note any wrong claim about the graph, hint, leakage, or unlabeled hypothetical — none reported by the board.

**Scorecard legibility (spec §16.1).** Does the scorecard read as evidence rather than a verdict?

- Evidence excerpts that clearly supported their criterion — not itemized by the board.
- Excerpts that did not support their criterion — not reported.
- Any aggregate score, verdict tone, or unlabeled mock — the board could not tell whether the scorecard was a real score. The scorecard is the **mocked evaluation** and must be visibly labeled "Mocked evaluator (not a real model)"; no aggregate score is shown (spec §4).

**Bugs observed (being fixed in separate tasks).**

- A Deep Dive probe failed deterministic validation (a quantity with no allowed source), and the UI showed a raw error with no recovery.
- The evaluation was shown as stale even though the submitted snapshot's hash matched the evaluation's hash.
- A session revision conflict blocked further editing after the failed submission.

## Recorded tier-2 data

The values below are from the **agent-run machine conformance suite** (the small
Milestone 1 run). They are the first real-provider measurement for the tier-2
rule set; Checkpoint B also records the rate the human observes in the live
session.

| Field | Value |
| --- | --- |
| Date | 2026-12-07 |
| Provider / model | deepseek / deepseek-chat |
| Capability tier | B |
| Rule-set / prompt / schema versions | tier-2 rule set 1; probe prompt 1; follow-up prompt 1; design-context projection 1; graph schema 1 |
| Calls / samples | 6 generated (3 probes + 3 follow-ups) + 6 labeled tier-2 cases |
| Tier-2 rejection rate (first real-provider run) | 0.0% (0 of 6 tier-2 decisions) |
| Tier-2 false-positive rate | 0.0% (0 of 2 labeled accepts rejected) |
| Tier-2 false-negative rate | 0.0% (0 of 4 labeled rejects accepted) |
| Per-rule rejection counts | none (0) |
| Pre-parse normalization counts (per operation) | all 0 (answer_clarification, generate_deep_dive_probe, continue_deep_dive, evaluate_revision) |
| Tier-1 structural rejections | 0 of 6 |
| Report path | `calibration/reports/conformance-url-shortener-20261207T034310Z.{json,md}` (local run output; gitignored) |

The recorded first real-provider tier-2 rejection rate is **0.0% (0 of 6 tier-2 decisions)** from the machine conformance run above. In the board's live Checkpoint B session the board hit **at least one tier-2 rejection**. A session-specific rejection rate cannot be computed because per-call rejection counts for the live session were not captured; the machine conformance rate is the recorded first real-provider tier-2 rate (spec §10.10, §16.1).

Command: `make conformance`, or `uv run calibration conformance --out calibration/reports` with the configured provider key. Real provider calls stay out of CI.

## Sign-off

- Board member: Board (human owner)
- Date: 2026-12-08
- Outcome: session completed; overall experience solid and the board would not have abandoned at any step. Address blockers — the bugs under "Bugs observed" are being fixed in separate tasks, and Milestone 1 exit waits on them (not closed here).
- Open high-severity findings from the slice review: list — (1) Deep Dive probe failed deterministic validation and the UI showed a raw error with no recovery; (2) evaluation shown as stale despite a matching submitted-snapshot hash; (3) session revision conflict blocked further editing after the failed submission.

## Notes

- The early workload probe was waived by the board on 2026-12-06; the waiver and the provisional §6.8 defaults are recorded in `docs/walkthrough/workload-probe.md`. Checkpoint B still revisits the workload question.
- These findings are transcribed from the board's Checkpoint B message (2026-12-08); they are the board's observations, not an agent's. This record is not a spec change and carries no spec, runbook, or product-code changes.
