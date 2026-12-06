# Calibration workspace

This directory holds non-secret calibration scaffolding: fixture and
expectation schemas, the runner configuration, and generated reports that are
safe to commit. The runner implementation lives in the backend `calibration`
module (`backend/src/groundwork/calibration/`).

**Held-out calibration fixtures are never stored here, in this repository, or
in any agent workspace** (spec §10.11). Do not look for them, ask for them, or
tune prompts against them. Fixture authoring is human work; this directory is a
placeholder until the calibration milestone defines the file formats.
