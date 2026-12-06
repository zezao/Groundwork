# Calibration workspace

This directory holds non-secret calibration scaffolding: fixture and
expectation formats, the authoring templates, the class manifest, the runner
configuration, and generated reports that are safe to commit. The runner
implementation lives in the backend `calibration` module
(`backend/src/groundwork/calibration/`).

**Held-out calibration fixtures are never stored here, in this repository, or
in any agent workspace** (spec §10.11). Do not look for them, ask for them, or
tune prompts against them. The manifest records only the held-out fixture's ID
and class.

**Authorship and acceptance.** The board owns the fixture set and its
acceptance (spec §10.11). The technical lead or implementing agents may draft
the human-readable fixtures; drafts are non-authoritative until the board
records either a review of the drafted content, which preserves the `verified`
path, or acceptance of agent-authored fixtures without review, which caps the
set at `unverified` and is recorded in the calibration report and the
verified-model registry notes. The judge model is never used to generate
fixtures. If the board does not author a held-out fixture, the calibration
report must state that no independent held-out fixture was used and that the
result is `unverified`.

## Authoring kit (Milestone 0)

- `authoring.md` — the human-readable fixture format, proposed for board
  approval, and the mechanical conversion rules.
- `fixtures/url_shortener/manifest.md` — the URL Shortener class matrix, the
  version references, and the required aggregate ordering. `us_adversarial` is
  held out by default; move that entry if the board prefers another class.
- `templates/<class>/fixture.md` and `templates/<class>/expectations.md` —
  empty templates for each required class. Copy a pair into
  `fixtures/url_shortener/<fixture_id>/` and replace the placeholders.
- `generated/` — local converter output; ignored by Git.

Commands (no provider calls are made):

```
make calibration ARGS="validate"
make calibration ARGS="convert --out calibration/generated"
make calibration-check
```

The validator reports line-addressed errors for missing sections, missing or
unknown columns, unknown bullets, bad enum values, and expectation evidence
that does not resolve. Missing non-held-out fixtures are warnings while
authoring; add `--require-complete` for the acceptance run.
