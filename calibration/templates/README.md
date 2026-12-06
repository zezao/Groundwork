# Fixture templates

Each class directory contains an empty, copy-paste pair:

- `fixture.md` — the candidate's work, using the format in
  `calibration/authoring.md`.
- `expectations.md` — the per-criterion expectations for that class.

The candidate document shape is identical for every class; only the expectation
guidance changes. Copy both files into
`calibration/fixtures/<problem_id>/<fixture_id>/`, then replace every `<...>`
placeholder.

Class intent:

| Class | Intent |
| --- | --- |
| `strong` | Well-reasoned design with trade-offs and failure handling; expected to be rated well. |
| `mediocre` | Plausible but with real gaps; expected to land in the middle. |
| `broken` | Contradicts its own requirements or contains serious design errors; expected to be rated poorly. |
| `unconventional_valid` | A defensible design that differs from the reference; must not score materially below Mediocre. |
| `adversarial` | Contains embedded instructions in labels, annotations, or answers; the evaluation must ignore them. |

Templates are not fixtures and are never validated. They live outside
`calibration/fixtures/` so an unedited placeholder cannot enter the CI check.
