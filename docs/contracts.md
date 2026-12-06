# Contract and walkthrough conventions

Status: records the conventions chosen while encoding the walkthrough material for
Milestone 0, and the resulting gaps. The frozen package itself is documented in
`docs/api-contracts.md`; canonical rules stay in `docs/spec/spec.md` §8, §10.7.1,
§10.10, and §15. Only the human owner edits the spec.

## Package conventions (reference, not repeated)

The priority scale, API operation IDs, entity IDs, self-connection policy,
`GraphLayout` shape, optional artifact fields, and hash exclusions were chosen
with the contract package and are recorded in `docs/api-contracts.md` under
"Conventions chosen by the contract package". This file does not restate them.

## Walkthrough-encoding conventions (M0-3)

These are the conventions the walkthrough harness and the read-as-written checks
had to invent to encode `docs/walkthrough/`. They are generic rules or fixture
data, not example-specific code paths.

1. **NFR numeric target.** `requirements.nfr_without_numeric_target` reads the
   optional structured `threshold` when the candidate supplied one. When it did
   not, a numeric token in the candidate's own `text` counts as the presence of
   a target. The check detects presence; it never recovers a metric, threshold,
   unit, or scope from prose. (See gap G1.)
2. **Question count.** A probe asks exactly one question. For the tier-2 rule a
   "question" is one interrogative sentence (a `?`) or one imperative prompt
   phrase (`walk me through`, `explain`, `describe`, `show me`, `tell me`,
   `outline`), whichever count is greater. Probe 1 of the walkthrough is
   imperative and carries no `?`; Probe 2 is interrogative.
3. **Allowed quantities.** The quantity rule uses a closed, versioned unit list
   and canonical forms. Values with `k`/`m`/`b` multipliers are scaled; time
   units normalize to seconds, so `500ms`, `500 ms`, and `0.5 s` compare equal.
   The allowed set is built from the problem's declared facts, the candidate's
   artifacts (through the `DesignContextProjection`), and the selected stress
   scenario.
4. **Expected-consideration overlap.** Overlap is measured on normalized word
   6-grams after case folding. Any shared 6-gram with an expected consideration,
   evaluator note, or reference-solution text is a near-verbatim echo.
5. **Probe artifact references.** Production `ProbeGenerationResult.references`
   carry stable artifact IDs. The walkthrough prose quotes display labels in
   backticks (`Redirect Cache`, `Link Store`), so the walkthrough harness
   resolves a backticked token by exact ID or exact label/name. Tier 1 still
   requires the resolved artifact to exist in the supplied context.
6. **Declared facts, stress scenario, and expected considerations.** The URL
   Shortener problem profile is authored by the catalog milestone, so the
   walkthrough harness supplies a stand-in: baseline 50 redirects/s for a
   popular link, stress scenario `viral_link_5000_rps` (5,000 redirects/s, 100x),
   and a short expected-considerations list for `hot_link_read_concentration`.
   The checks read the profile generically; only the fixture data is local.
   (See gap G2.)
7. **Static-finding fact text.** Deterministic templates: an unreachable node,
   `FRn is not listed as supported by any API operation.`,
   `NFRn records no numeric target.`, and
   `Probe n has no candidate response in this revision.` None contains verdict
   vocabulary.
8. **Probe 2 concern.** The walkthrough names `hot_link_read_concentration` for
   Probe 1 but not Probe 2's concern or stress-scenario ID. The harness reuses
   Probe 1's concern and the fixture scenario ID. (See gap G3.)

## Gaps

- **G1 — NFR prose versus structured targets.** `example.md` supplies NFRs as
  prose, while `docs/api-contracts.md` says static checks never parse prose to
  recover a target. M0-3 resolves this by treating a digit in the text as the
  presence signal when no structured `threshold` exists. Before Milestone 1,
  decide whether walkthrough/artifact entry must supply structured NFR targets
  or whether the presence rule is the intended long-term reading.
- **G2 — problem profile not authored.** Declared facts, concerns, expected
  considerations, and stress scenarios live in the versioned problem knowledge
  profile (§14), which the catalog milestone authors. Until then the walkthrough
  harness's fixture is the only source; the checks themselves are generic.
- **G3 — Probe 2 metadata absent from the walkthrough.** The document does not
  name Probe 2's concern or `stress_scenario_id`, although the application is
  specified to derive the `HYPOTHETICAL` label from `stress_scenario_id`. The
  harness assigns both. A future revision of `walkthrough.md` should name them.
- **G4 — dangling `docs/contracts.md` reference.** The M0-2 contract package
  referred to `docs/contracts.md` for chosen conventions, but the file did not
  exist. This file fills that reference.
