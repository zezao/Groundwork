# Deferred work — static analysis and related checks

This document records work deliberately not included in V1 but designed for, so it can be added later without renegotiating contracts or reworking calibration fixtures. It is not part of the specification (`docs/spec/spec.md`) and does not override it.

## Context

The spec (§10.7.1) defines `static_findings` as a generic container for deterministic facts about the submitted revision. V1 ships four check kinds. The container is fixed; the check-kind set is versioned configuration. This document records what is deferred, why, and the guardrails that keep deferral cheap.

## In V1 (for reference)

- `graph.orphan_node` (entry nodes are `client` and `external_system`; the check does not run when the graph has neither)
- `requirements.unlinked_api` (P0 functional requirements only; reads `supports_requirement_ids`, so it reports a missing recorded link, not missing coverage)
- `requirements.nfr_without_numeric_target`
- `deep_dives.unanswered_probe`

Findings are displayed separately from criteria, passed to the judge, never gated, never statused. See §10.7.1 for the authoritative definition.

## Deferred — addable without contract changes

### 1. Additional static finding kinds

Candidates, not exhaustive:

- `graph.no_entry_node` — the graph has no `client` or `external_system` node, so `graph.orphan_node` could not run.
- `entity.without_primary_key` — an entity declaring no primary identifier.
- `requirements.nfr_without_scope` — an NFR with a numeric target but no declared scope (endpoint, region, window). Because checks never read scope from prose (§10.7.1), it would read only the structured `scope` field and so fire on every prose NFR. Add it only if structured targets become required or `scope` gets a default; revisit after Checkpoint B.
- `api.operation_without_error_semantics` — an operation declaring no error behavior.
- `graph.disconnected_components` — more than one connected component in an otherwise non-trivial graph.
- `graph.custom_role_without_name` — a custom role with no `custom_role_name`.
- `annotations.excessive_length` — an annotation beyond a configured threshold.

These are additive: configuration plus tests, no spec change, no contract version bump.

### 2. Estimate arithmetic checks

If estimates are structured enough (an input, an output, and a unit per estimate), arithmetic like "100M/day ≈ 1160/s" becomes mechanically verifiable.

**Deferred because** the V1 estimate schema does not force structured input, and forcing it now would add artifact-entry burden before Checkpoint B has measured tolerance for that burden. Revisit after Checkpoint B.

### 3. Tier-2 false-positive threshold as a blocking gate

V1 measures both false-positive and false-negative rates in the conformance suite but does not gate on either. Deferred because a threshold chosen before the first measurements is a guess, and because a blocking FP threshold needs careful negotiation with the value it protects.

### 4. Semantic findings

Examples: "NFR target may not be achievable given the declared capacity estimate", "this API shape suggests the entity model under-specifies X".

**Permanent deferral from `static_findings`.** These require judgment and belong to the judge, not to deterministic code. If ever added as a distinct concept, they must not live in `static_findings` and must not carry a status.

## Permanent non-goals

These are not deferred; they are rejected.

### Findings become navigation gates

A static finding never blocks phase progression or submission. The gate set (§4) is defined separately and is not extended by findings. A candidate can submit with any number of findings and receive feedback on all of them.

### Findings carry PASS/PARTIAL/FAIL or contribute to a score

Findings are facts. The judge decides significance. Any interface that surfaces a finding as a status, badge, score, or percentage has re-introduced a verdict the code did not produce.

### Findings are model-authored

The model may reference a finding by `finding_id` in a rationale, but it never invents one. If the model produces static-finding-shaped output, it is discarded.

## Guardrails for adding deferred items

When a new check kind is added:

1. **Configuration and tests, no contract change.** New kinds go in the versioned check-kind set (§10.7.1). The `StaticFinding` container is unchanged.
2. **Neutral `fact_text`.** No verdict vocabulary. Enforced against the same vocabulary list used by tier 2.
3. **Positive and negative tests.** Every kind needs a revision that triggers it and a revision that does not, plus a revision triggering none.
4. **Deterministic across runs.** No dependence on time, ordering, or environment.
5. **Not a gate, not a status, not a score.** If adding the check requires changing any of these, it is not a static finding.
6. **Additive deployment.** Adding a kind does not change existing evaluations, existing `StaticFinding` records, or the calibration registry.

## Review triggers

Revisit the deferred list when:

- Checkpoint B shows that artifact workload is tolerable with room to spare — that may justify structured estimates and estimate arithmetic.
- The first conformance-suite report shows a tier-2 false-positive rate high enough to hide real interviewer value.
- A calibration report shows the judge repeatedly missing the same structural fact — that fact is a candidate for a new check kind.

## Ownership

Maintained by the human owner alongside `docs/spec/spec.md`. Not part of any milestone's exit condition. Not enforced by CI. It exists so that "we'll do it later" has a written home.
