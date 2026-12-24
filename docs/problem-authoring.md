# Problem authoring

Canonical rules: `docs/spec/spec.md` §14.3.

Problem profiles are versioned JSON files under
`backend/src/groundwork/catalog/data/`, parsed by
`backend/src/groundwork/catalog/profile.py` into the frozen `ProblemProfile`
model. Drafts may live under `docs/problem-authoring/drafts/` until they are
ready to be activated in the catalog; drafts are not loaded at runtime.

## Profile schema version 2

`ProblemProfile.schema_version` is 2. Version 2 replaces the URL
Shortener-specific reference-solution fields with an ordered, problem-authored
section list:

- `requirements_restated` — the problem's requirements restated briefly.
- `sections` — one or more ordered objects with a stable local `key`, a
  candidate-facing `title`, and `content`. Authors choose keys and titles that
  fit the problem (for example `delivery_path` and `presence_and_history` for
  Real-Time Chat, or `redirect_path` and `analytics_path` for URL Shortener).
  Keys must be unique within the reference solution.
- `alternatives` — decisions with two options and their trade-off.
- `strong_deep_dive` — what strong Deep Dive reasoning covers.

The scorecard renders `sections` in order using each section's title; it has no
hardcoded problem-specific labels. Unknown fields are rejected at every level,
and profiles with an unsupported `schema_version` fail validation. Version 1
profiles are not supported: their shape coupled the reference solution to URL
Shortener. There is no persisted profile document to migrate because sessions
store only pinned version references and evaluations persist candidate results,
not the profile. Update checked-in profiles and drafts to version 2.

Profile validation runs deterministically when the catalog is loaded and in
tests; stress scenarios must exceed their declared baseline, duplicate IDs and
duplicate reference-section keys are rejected, and every rubric criterion must
be covered by a concern. Canonical authoring requirements remain in spec §14.3.
