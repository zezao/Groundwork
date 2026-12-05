# Stitch design reference

Screens exported from Google Stitch, used as the visual reference for Groundwork. Read this file before opening any screen.

## How to use these files

- **The HTML is reference only.** It is generated markup that loads Tailwind, fonts, and icons from CDNs and draws the architecture canvas with hand-built SVG. Do not copy it. Rebuild each screen as idiomatic React using the tokens in `../design-system.md`, and use React Flow for the real canvas (spec §6.1).
- **Read the screenshot first.** Each screen folder holds `code.html` and, once exported, `screen.png`. The PNG is the clearest statement of intended composition; use the HTML to confirm exact spacing, labels, and states.
- **Who wins when sources disagree.** Behavior, content rules, and requirements come from `docs/spec/spec.md`. Visual composition comes from these screens. If they conflict, raise it in your issue. Do not guess.
- **Sample data is illustrative.** Problem names, numbers, and model names in the mockups are placeholders.

## Layout

```text
stitch/
  README.md
  light/<screen>/code.html, screen.png
  dark/<screen>/code.html, screen.png      # same screen names as light/
```

Dark screens use the same folder names as their light counterparts.

## Screen index

| Screen folder | What it shows | Spec |
|---|---|---|
| `groundwork_brand_identity_node_graph_g` | Selected Node-Graph G mark and wordmark | §6.1 |
| `problem_catalog` | Problem catalog and session entry | §6.4, §14 |
| `attempt_history` | Attempt history and filters | §6.4, §9 |
| `settings_providers_privacy` | Providers, keys, active model, privacy disclosure | §11 |
| `architecture_workbench_default_edge_legend` | Default workbench with compact edge legend | §6.3, §4 |
| `workbench_phase_2_entities_api` | Phase 2: entities and API contracts in the Spec Drawer | §4 |
| `component_picker_role_first` | Role-first component picker | §4 |
| `workbench_custom_component_creation` | Creating a custom component | §4 |
| `workbench_selected_node_inspector` | Selection Inspector, node selected | §4, §6.7 |
| `workbench_selected_edge_inspector` | Selection Inspector, edge selected | §4, §6.7 |
| `edge_visual_semantics_legend` | Edge line-pattern semantics | §4 |
| `deep_dive_active_challenge` | Deep Dive question with the hypothetical label | §4, §6.5 |
| `deep_dive_recoverable_failure` | Interviewer failure with Retry, Skip, Finish | §4, §5.6, §6.5 |
| `deep_dive_completion_review` | Deep Dive completion review | §4, §6.5 |
| `submission_review_modal_over_workbench` | Submission review and explicit confirmation | §4, §5 |
| `evaluation_dashboard` | Scorecard with verified evaluator | §4, §10.11 |
| `evaluation_dashboard_unverified_model` | Scorecard with unverified-model notice | §10.11 |
| `evaluation_dashboard_stale_revision` | Scorecard with stale-revision banner | §9 |

## Not included on purpose

Two decision boards from the design process (a theme-toggle placement comparison and a typography comparison) are not part of this reference. The decisions they led to are recorded in the spec and in `../design-system.md`: dark theme included, body font Commissioner.
