# Judge calibration

Status: the real headless judge exists; the calibration runner and reports do
not yet. Canonical rules: `docs/spec/spec.md` §10.11 and §15.

The judge prompt template lives in `backend/src/groundwork/evaluation/prompt.py`
(version `1`) and maps each URL Shortener rubric criterion, including its
pass/partial/fail definitions, from the catalog profile. The runtime in
`backend/src/groundwork/evaluation/judge.py` builds the frozen `JudgeInput`,
calls the gateway's `evaluate_revision` operation, and applies tier-1
criterion-set and evidence-anchoring checks with one constrained repair.

Every evaluation currently records `calibration_status = "unverified"` because
the verified-model registry is not built yet. Calibration fixtures,
expectations, the runner, reports, and the registry belong to the `calibration`
module and the Milestone 2 calibration follow-up. Held-out fixtures are never in
this repository or any agent workspace, and agents never tune against them.
