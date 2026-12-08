# Stitch design reference

Screens exported from Google Stitch, used as the visual reference for Groundwork. Read this file before opening any screen.

## How to use these files

- **The HTML is reference only.** It is generated markup that loads Tailwind, fonts, and icons from CDNs and draws the architecture canvas with hand-built SVG. Do not copy it. Rebuild each screen as idiomatic React using the tokens in `../design-system.md`, and use React Flow for the real canvas (spec §6.1).
- **Read the screenshot first.** Each screen folder holds `code.html` and `screen.png`. The PNG is the clearest statement of intended composition; use the HTML to confirm exact spacing, labels, and states.
- **Who wins when sources disagree.** Behavior, content rules, and requirements come from `docs/spec/spec.md`. Visual composition comes from these screens. If they conflict, raise it in your issue. Do not guess.
- **Sample data is illustrative.** Problem names, numbers, and model names in the mockups are placeholders.

## Provenance

The screens were exported from the Google Stitch project **"Groundwork Canvas Design System"** (`projects/10191095557813014955`). For every screen, the Stitch HTML export is the source and `screen.png` is a derived artifact; the two must not drift, so regenerate the PNG after any `code.html` change. Stitch's per-screen screenshot is empty for this project, so the PNG must be rendered from `code.html` rather than downloaded.

The committed set is curated: 28 light and 26 dark screens (54 total). The two decision boards named under [Not included on purpose](#not-included-on-purpose) are deliberately excluded.

## Layout

```text
stitch/
  README.md
  groundwork_design_system.md      # raw Stitch design-system export
  light/<light-folder>/code.html, screen.png
  dark/<dark-folder>/code.html, screen.png
```

Light and dark folders are not always named identically because each theme is exported separately. The index below maps every light folder to its dark counterpart; a dash means no dark export exists.

## Screen index

| Light folder | Dark folder | What it shows | Spec |
|---|---|---|---|
| `groundwork_brand_identity_node_graph_g` | — | Selected Node-Graph G mark and wordmark | §6.1 |
| `problem_catalog` | `problem_catalog_dark` | Problem catalog and session entry | §6.4, §14 |
| `attempt_history` | `attempt_history_dark` | Attempt history and filters | §6.4, §9 |
| `settings_providers_privacy` | `settings_providers_privacy_dark` | Providers, keys, active model, privacy disclosure | §11 |
| `architecture_workbench_default_edge_legend` | `architecture_workbench_dark` | Default workbench with compact edge legend | §6.3, §4 |
| `component_picker_role_first` | `component_picker_dark` | Role-first component picker | §4 |
| `workbench_custom_component_creation` | `workbench_custom_component_dark` | Creating a custom component | §4 |
| `workbench_selected_node_inspector` | `workbench_node_inspector_dark` | Selection Inspector, node selected | §4, §6.7 |
| `workbench_selected_edge_inspector` | `workbench_edge_inspector_dark` | Selection Inspector, edge selected | §4, §6.7 |
| `workbench_expanded_comboboxes_role_api_verb` | `workbench_expanded_comboboxes_role_api_verb_dark` | Workbench with the role and API-method comboboxes expanded | §4, §6.7 |
| `edge_visual_semantics_legend` | — | Edge line-pattern semantics | §4 |
| `workbench_phase_1_scoping_requirements` | `workbench_phase_1_scoping_requirements_dark` | Phase 1: clarifications, functional requirements, NFR targets, gate status | §4, §6.3 |
| `workbench_phase_1_add_nfr_state` | `workbench_phase_1_add_nfr_state_dark` | Phase 1: adding an NFR with an optional structured target | §4, §6.8 |
| `workbench_phase_1_edit_fr_state` | `workbench_phase_1_edit_fr_state_dark` | Phase 1: editing a functional requirement and its priority | §4 |
| `workbench_phase_1_assumptions_capacity` | `workbench_phase_1_assumptions_capacity_dark` | Phase 1: assumptions and capacity estimates with math | §4 |
| `workbench_phase_1_edit_assumption_math` | `workbench_phase_1_edit_assumption_math_dark` | Phase 1: editing an assumption and a capacity calculation | §4 |
| `workbench_phase_2_entities_api` | `workbench_phase_2_entities_api_dark` | Phase 2: entities and API contracts in the Spec Drawer | §4 |
| `workbench_phase_2_add_entity_state` | `workbench_phase_2_add_entity_state_dark` | Phase 2: adding an entity, fields, and relationships | §4, §6.8 |
| `workbench_phase_2_entity_details_tab` | `workbench_phase_2_entity_details_tab_dark` | Phase 2: entity Details tab with purpose and lifecycle notes | §4 |
| `workbench_phase_2_api_guarantees_tab` | `workbench_phase_2_api_guarantees_tab_dark` | Phase 2: API contract Guarantees tab | §4 |
| `workbench_phase_2_edit_data_flow_step` | `workbench_phase_2_edit_data_flow_step_dark` | Phase 2: editing an optional data flow step | §4 |
| `deep_dive_active_challenge` | `deep_dive_active_challenge_dark` | Deep Dive question with the hypothetical label | §4, §6.5 |
| `deep_dive_recoverable_failure` | `deep_dive_recoverable_failure_dark` | Interviewer failure with Retry, Skip, Finish | §4, §5.6, §6.5 |
| `deep_dive_completion_review` | `deep_dive_completion_review_dark` | Deep Dive completion review | §4, §6.5 |
| `submission_review_modal_over_workbench` | `submission_review_dark` | Submission review and explicit confirmation | §4, §5 |
| `evaluation_dashboard` | `evaluation_dashboard_dark` | Scorecard with verified evaluator | §4, §10.11 |
| `evaluation_dashboard_unverified_model` | `evaluation_dashboard_unverified_dark` | Scorecard with unverified-model notice | §10.11 |
| `evaluation_dashboard_stale_revision` | `evaluation_dashboard_stale_dark` | Scorecard with stale-revision banner | §9 |

## Regenerating the screenshots

Each `screen.png` is rendered from its sibling `code.html` with Playwright. The recipe is pinned so regeneration is reproducible:

| Setting | Value |
|---|---|
| Viewport | 1440 × 900 CSS px |
| Device scale factor | 2 (output is 2880 px wide) |
| Screenshot | full page |
| Wait | `load`, then `networkidle` (best effort), `document.fonts.ready`, then 800 ms |

The 52 screens whose page wrapper carries the export's `min-h-[1024px]` annotation are 1024 CSS px tall (2048 px output) regardless of the 900 px viewport; taller pages grow to their content. The two full-bleed screens without that wrapper (`groundwork_brand_identity_node_graph_g` and `edge_visual_semantics_legend`) are 900 CSS px tall (1800 px output). That is why heights vary while the width is always 2880 px.

Rendering needs network access to `cdn.tailwindcss.com` (Tailwind) and `fonts.googleapis.com` / `fonts.gstatic.com` (Space Grotesk, Commissioner, Space Mono). Offline renders fall back to system fonts and do not match.

### Toolchain and dependency choice

Playwright is **not** a committed dependency. `make stitch-screens` installs the pinned `playwright@1.65.2` package and its Chromium build into a disposable local cache (`~/.cache/groundwork/stitch-render` by default; override with `STITCH_RENDER_CACHE=...`), then renders every screen. Re-rendering the committed HTML with this pin reproduces the checked-in PNGs byte for byte.

```bash
make stitch-screens                               # all screens
make stitch-screens ARGS="light/problem_catalog"  # filter by path substring
```

If Playwright is already available, `node scripts/render_stitch_screens.mjs [filter...]` renders directly; set `PLAYWRIGHT_MODULE` to the package path if it is not resolvable.

### Refreshing `code.html` from Stitch (agent step)

Stitch is an MCP tool, not a repository CLI; only the rendering is scripted. To pull the current HTML:

1. `list_projects`, then select **Groundwork Canvas Design System** (`projects/10191095557813014955`).
2. `list_screens` with that project id. Each screen exposes an `htmlCode.name`; its `screenshot` is empty and must not be relied on.
3. For each curated screen, call `download_file` with `htmlCode.name` and write the returned HTML to the matching `light/<folder>/code.html` or `dark/<folder>/code.html` (the index above maps the folders). Skip the two decision-board screens.
4. Review the diff before rendering. The checked-in export normalizes the page wrapper from `min-h-screen` to `min-h-[1024px]` and records `data-stitch-vh="min-h-[1024px]===min-h-screen"`; keep that annotation, or the 1024 px design height—and the PNG dimensions—will change. Some MCP clients also scrub attribute values that resemble tokens, so reject non-visual diffs.
5. Run `make stitch-screens`, review `git diff --stat` for changed PNGs, and commit only genuine visual changes. Update the [Screen index](#screen-index) if screens, folders, or themes change.

## Design system export

`groundwork_design_system.md` is the raw design-system export bundled with the screens. `../design-system.md` is the curated reference and wins when the two differ. The export's Components section names `@components/*.html` sticker sheets; those files are not included in the Stitch export.

## Not included on purpose

Two decision boards from the design process are not part of this reference, although the Stitch export contains them:

- `theme_toggle_header_options_comparison` compares three placements for the theme toggle: a global top-bar icon button on every screen, a Settings segmented control plus the ⌘K command, and a hybrid entry-header toggle plus ⌘K in the workbench.
- `typography_alternatives_deep_dive_preview` compares the current font triad against three technical alternatives on Deep Dive copy.

The decisions they led to are recorded in the spec and in `../design-system.md`: an icon-button theme toggle in the application header and Commissioner as the body font.

These two screens are the only exclusions from the regeneration and curation flow. Do not render or commit them.
