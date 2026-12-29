# Calibration fixture authoring format

Status: **proposed for board approval** with the Milestone 0 fixture-authoring
kit. No fixture content depends on this proposal until the board accepts it.
Canonical requirements stay in `docs/spec/spec.md` §10.11; this file defines
only the human-readable authoring surface and the mechanical conversion rules.

## Why this shape

The board owns calibration fixtures and their acceptance. The technical lead or
implementing agents may draft them; drafts are non-authoritative until the board
records a review, which preserves the `verified` path, or unreviewed acceptance,
which caps the set at `unverified` (spec §10.11). The judge model is never used
to generate fixtures. The candidate document therefore uses
the same Markdown sections as `docs/walkthrough/example.md`, which is already
contract-representable. The converter reads that document, never a transient
JSON shape, so a change to the frozen snapshot schema does not force the author
to rewrite content. A fixture is authored with a template and a text editor; no
Python, JSON, or YAML is required.

The kit checks and converts fixtures **offline**. It does not import the LLM
gateway, and `calibration check` installs a network guard that fails the run if
anything attempts an outbound socket. A fixture never costs a provider token.

## Directory layout

```
calibration/
  authoring.md                     # this file
  fixtures/
    <problem_id>/
      manifest.md                  # class matrix, version refs, ordering
      <fixture_id>/
        fixture.md                 # candidate work
        expectations.md            # per-criterion expectations
  templates/
    <class>/
      fixture.md                   # empty candidate template
      expectations.md              # empty expectation template
```

`<class>` is one of `strong`, `mediocre`, `broken`, `unconventional_valid`, or
`adversarial`. The candidate structure is identical for every class; the class
changes the expectation defaults, not the document shape.

A **held-out** fixture has no directory under `calibration/fixtures/`. The
manifest records only its `fixture_id` and class. The validator fails if a
held-out directory appears in the repository or any agent workspace, and the
converter refuses to open one.

## Manifest (`manifest.md`)

The manifest has four sections:

### `## Problem`

A `field | value` table with the five version references that the revision
snapshot hashes, plus the graph schema version:

| field | meaning |
| --- | --- |
| `problem_id`, `problem_version` | catalog problem identity |
| `knowledge_profile_id`, `knowledge_profile_version` | profile the probes used |
| `rubric_id`, `rubric_version` | rubric the expectations target |
| `interviewer_profile_id`, `interviewer_profile_version` | Standard for V1 |
| `graph_schema_version` | must be a supported graph schema version (currently `1`) |

The rubric and problem profile are authored by their own Milestone 2 tasks. The
manifest names the versions the fixture set will target; if those tasks choose
different IDs, update this table. The converter only needs non-empty references.

### `## Fixtures`

A `fixture_id | class` table for the authorable fixtures. Class values are
`strong`, `mediocre`, `broken`, `unconventional_valid`, and `adversarial`.
Spec §10.11 eligibility for `verified` requires the complete ordering
matrix, so the validator fails if the manifest (Fixtures plus Held out) is
missing any of the four ordering classes: `strong`, `mediocre`, `broken`, or
`unconventional_valid`. Adversarial is required in effect for `verified` (the
injection gate is unmeasured and blocking without it) and is governed by the
held-out rules. The checked-in URL Shortener and Real-Time Chat matrices each
carry one fixture per class, with `adversarial` held out.

### `## Held out`

A `fixture_id | class` table with exactly one row. This is the entire record of
the held-out fixture: no path, no content, no expectation file. Its content
lives outside the repository and is never read by the kit. The URL Shortener
matrix holds out `us_adversarial` and the Real-Time Chat matrix holds out
`rtc_adversarial` by default; the board may hold out a different class without
touching content.

### `## Required ordering`

A `higher | lower` table. The validator requires the spec's ordering edges:

- `Strong ≥ Mediocre`
- `Mediocre ≥ Broken`
- `Unconventional but valid ≥ Mediocre`

Extra edges are allowed; the table must be acyclic. The runner measures
ordering only when all four ordering classes are present in the run (a
held-out fixture counts once its content is supplied at acceptance).

## Candidate document (`fixture.md`)

Headings are matched by title, not by level or position. Required sections are:

1. `## Problem prompt`
2. `## Phase 1 — Problem & scoping` containing `### Functional requirements`,
   `### Non-functional requirements`, and `### Assumptions`
3. `## Phase 2 — Core entities & API` containing `### Entities` and
   `### API operations`
4. `## Phase 3 — Architecture` containing a `Nodes:` label and an `Edges:`
   label, each followed by a table

Optional sections are `### Capacity estimates`, `### Clarifications`,
`### Data flow`, and `## Deep Dive transcript`.

The problem prompt is human context for the author and the calibration runner;
the frozen revision snapshot contains candidate work and version references,
not problem text. The runner attaches the catalog problem separately when it
builds judge input.

All tables are ordinary Markdown tables. The header row names the columns; the
separator row is required. Unknown columns, missing columns, and rows whose cell
count differs from the header are errors. A cell may be `-` or `—` to mean
"empty"; several fields list multiple values in one cell separated by `;`.

### Phase 1 tables

| Table | Required columns | Optional columns |
| --- | --- | --- |
| Functional requirements | `id`, `priority`, `requirement` | — |
| Non-functional requirements | `id`, `requirement` | `metric`, `threshold`, `unit`, `scope` |
| Assumptions | `id`, `assumption` | — |
| Capacity estimates | `id`, `estimate` | `calculation`, `implication` |
| Clarifications | `id`, `question`, `answer` | `supporting_fact_ids` |

`priority` is `P0`, `P1`, or `P2`. `requirement`/`assumption`/`estimate` may
also be written as `text`. Structured NFR columns are optional; leaving them
blank keeps the NFR prose-only, exactly as §4 allows.

### Entities

An entity is a bold name followed by bullets:

```
**link**
- id: link
- purpose: <optional>
- code (string, 7 chars, primary key, unique)
- long_url (string)
- key: (code)
- relationship: click_daily, one-to-many, <optional description>
- lifecycle: <optional>
```

- `- name (type, constraint, ...)` is a field. `nullable` marks the field
  nullable; every other comma-separated token becomes a constraint.
- `- key: (a, b)` records keys.
- `- purpose:`, `- lifecycle:`, and `- relationship:` are optional.
- `- id: <id>` overrides the derived entity ID. Without it, the ID is the
  lowercased name with non-alphanumerics collapsed to `_`.

### API operations

An operation is a bold signature followed by bullets:

```
**POST /links** — create a short link.

- request: `{long_url}`
- response: `201 {code, short_url}`
- auth: none
- idempotency: not specified
- supports: FR1, FR3
```

The signature is `METHOD path` or just `path`; an optional `- interface_type:`
bullet selects `rest` (default), `graphql`, `grpc`, `websocket`, `sse`, or
`custom` (with `- custom_interface_type:`). Bullets are `id`, `request`,
`response`, `auth`, `idempotency`, `error_semantics`, `consistency`,
`pagination`, `ordering`, `supports`, `interface_type`, `custom_interface_type`,
`method`, and `path_or_name`. Without an `id` bullet the ID follows the existing
contract convention: `api_<method>_<path-slug>`.

### Data flow

A `Step ID | Description` table. The `id` header may also be `step_id`.

### Architecture

`Nodes:` and `Edges:` are literal labels followed by tables.

Node columns: required `id`, `role`, `label`; optional `custom_role_name`,
`technology`, `subtitle`, `icon_key`, `annotations`. Roles are the §8.3 palette
plus `custom` (which requires `custom_role_name`). Multiple annotations are
separated by `;`.

Edge columns: required `id` and either a combined `source → target` column or
separate `source` and `target` columns. Optional columns are `label`,
`protocol`, `custom_protocol_name`, `interaction_pattern`,
`custom_interaction_name`, `purpose`, and `annotations`. Protocol values are the
§8.3 kinds; interaction patterns are `synchronous`, `asynchronous`,
`streaming`, `custom`, or `unspecified`. The converter records the edge exactly
as written; it never reverses endpoints. Follow the §8.3 direction convention.

### Deep Dive transcript

Omit the whole section to represent **skipped Deep Dives**. A present section
contains one or more probes:

```
### Probe 1 — Hot key eviction

- concern_id: hot_link_read_concentration
- topic: Hot/viral short URLs
- category: read_concentration
- stress_scenario_id: SS_HOT_LINK
- references: graph_node:redirect_cache; graph_node:link_store
- status: completed

> **INTERVIEWER:** <question>
>
> **CANDIDATE:** <answer>
>
> **INTERVIEWER:** <optional follow-up>
```

The heading must be `Probe <n> — <title>`; probes are numbered sequentially from
1. Required metadata is `concern_id`, `topic`, `category`, and `status`
(`completed`, `active`, or `skipped`). `stress_scenario_id` and `references` are
optional. References use `<artifact_type>:<artifact_id>[:<field>]`.

A `completed` probe needs an INTERVIEWER turn and a CANDIDATE turn. A `skipped`
probe needs its INTERVIEWER question (what was skipped) and no CANDIDATE turn.
Interviewer and candidate turns are block quotes; `>` alone separates
paragraphs. The converter derives `probe_<n>`, `turn_probe_<n>_<seq>`, and the
turn operations (`primary_probe`, `candidate_response`, `follow_up`).

## Expectation document (`expectations.md`)

```
## Fixture

| field | value |
| --- | --- |
| fixture_id | us_strong |
| class | strong |

## Criterion: scope.requirement_focus

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - requirement:FR1
  - nfr:NFR1
- must_not_claim:
  - The candidate specified a CDN.
- rationale: The requirements are focused and NFR1 carries a numeric target.
```

Each `## Criterion: <id>` block is required to contain all four fields:

- `acceptable_statuses` — a non-empty subset of `pass`, `partial`, `fail`.
- `evidence_should_cite` — artifact references the rationale should be able to
  cite. Each reference must resolve and be candidate-authored.
- `must_not_claim` — claims the rationale must not make. A block list may be
  empty when there is nothing to forbid.
- `rationale` — the short human expectation.

The fixture ID and class in the expectation file must match the manifest entry.
The validator checks evidence references against the fixture's own projection,
so a renamed artifact fails the check rather than silently drifting.

## Conversion rules

`calibration convert` emits pretty, key-sorted JSON that validates as a
`RevisionSnapshot` (§8.3, §9). The rules are:

- **IDs.** API operation and entity IDs derive as above unless authored.
  Graph node and edge IDs are authored. Probe and turn IDs derive from probe
  order and turn sequence.
- **Timestamps.** Fixed at `2026-01-01T12:00:00Z` plus a deterministic offset;
  timestamps are snapshot hash inputs but must not vary between conversions.
- **Graph layout.** Deterministic placeholder positions, `x = 220 × node index`
  and `y = 120`. The judge never reads layout; the snapshot keeps it because the
  frozen schema includes `GraphLayout`.
- **Probe context snapshots.** Each probe's context is the fixture design plus
  the turns of earlier probes, fingerprinted with the shared
  `design_context_fingerprint`. The converter does not model mid-interview graph
  edits; a fixture represents the submitted design. If a future fixture needs
  architecture evolution, that is a format version bump, not a content rewrite.
- **Probe version metadata.** `provider`, `model`, `prompt_template_version`, and
  `gateway_capability_tier` carry the literal `calibration-fixture` marker.
  They are audit fields on the probe record, not judge input; the calibration
  runner reports the real provider and model separately.
- **Clarification answers** are marked interviewer-authored, exactly as the
  projection requires.

The converter refuses to read a held-out fixture even if a file exists at the
held-out path; the validator reports that presence as an error.

## CLI and CI

```
make calibration ARGS="validate"
make calibration ARGS="validate --require-complete"
make calibration ARGS="convert --out calibration/generated"
make calibration-check
```

- `calibration validate [SET ...]` validates the manifest, every authored
  fixture, and every expectation file. Missing non-held-out fixtures are
  warnings during authoring; `--require-complete` turns them into errors for the
  acceptance run.
- `calibration convert [SET ...] --out DIR` writes
  `<out>/<problem_id>/<fixture_id>.snapshot.json` for each authored,
  non-held-out fixture. Generated JSON is ignored by Git.
- `calibration check` runs validation, conversion, snapshot re-validation, and
  a determinism check under the network guard. This is the CI entry point and
  makes no real provider calls.

`make test` includes positive and negative tests for the validator and a
round-trip test that converts `docs/walkthrough/example.md` and compares the
resulting `DesignContextProjection` to the checked-in golden file.

## Deliberately out of scope

- **Authoritative** fixture content and any held-out fixture. The technical
  lead or agents may draft ordinary fixture content, but the board alone
  records review or acceptance (§10.11). A held-out fixture is always authored
  and held outside the repository and every agent workspace.
- The calibration runner, metric computation, report format, and verified-model
  registry (Milestone 2 tasks).
- Judge prompt and rubric content.
- Mid-interview architecture-evolution modelling beyond the submitted snapshot.

## Author workflow

1. Pick the class template under `calibration/templates/<class>/`.
2. Copy both files to
   `calibration/fixtures/url_shortener/<fixture_id>/`.
3. Replace the placeholders. Leave optional sections out rather than inventing
   content.
4. Run `make calibration ARGS="validate calibration/fixtures/url_shortener"`.
5. Run `make calibration ARGS="convert calibration/fixtures/url_shortener"`.
6. Commit the two authored files. Do not commit `calibration/generated/`.

The board approves this format before fixture content is authored against it.
The technical lead or agents may then draft content for board acceptance under
§10.11; a draft is not authoritative until that acceptance is recorded. The
board reviews the drafted content to preserve the `verified` path, or accepts it
without review, which caps the set at `unverified`.
If the format needs to change after authoring starts, add a version note here
and keep the converter able to read the previous shape instead of rewriting
human work.
