# Judge calibration

Status: skeleton. Canonical rules: `docs/spec/spec.md` §10.11 and §15.

Calibration fixtures, expectations, the runner, reports, and the verified-model
registry belong to the `calibration` module. Held-out fixtures are never in
this repository or any agent workspace, and agents never tune against them.
This document will be written with the calibration milestone.
