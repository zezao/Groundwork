# Interviewer orchestration

Status: Phase 1 clarification implemented; Deep Dive orchestration skeleton.
Canonical rules: `docs/spec/spec.md` §8.1, §5.6, §10.2–§10.5.

Deep Dives are a bounded, application-controlled state machine, not an
autonomous agent runtime. The backend decides whether a request is allowed and
applies the transition; the model cannot mutate records, the graph, or state.
The interviewer never grades (spec §10.6).

## Phase 1 clarification

The `interview` module owns the clarification operation. The service:

- loads the session's pinned problem profile and checks that the bundled
  version still matches;
- enforces the profile's question budget before calling the provider;
- builds a prompt from the public prompt, the answerable facts with stable IDs,
  the clarification policy, and the candidate's question — never the draft
  architecture, concerns, rubric, stress scenarios, or reference solution;
- treats the candidate's question as untrusted data;
- resolves every supporting fact ID against the answerable set and runs the
  shared tier-1/tier-2 rules plus the technology/pattern rule;
- replaces an unsupported or invalid answer with the standard "not specified"
  fallback rather than weakening it, and records rejection counts by rule ID;
- persists the exchange with a per-session sequence and idempotent retries, and
  keeps the provider call outside the database transaction.

`InterviewService.load_exchanges` exposes the persisted history in the frozen
`ClarificationExchange` shape for a submitted snapshot. The real provider is
used by the running application; tests and CI inject a canned transport.

## Deep Dives

This section will be written with the Deep Dive orchestration issue.
