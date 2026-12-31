---
name: "Groundwork — Drafting Workbench"
description: "A light-first, neutral-slate engineering workbench pairing editorial RFC clarity, spatial architecture drafting, and deterministic compiler-style gate feedback."
---

## Overview

Groundwork is a local-first, self-hostable system design interview workbench built for senior and staff engineers. The interface pairs a clean, light-first engineering aesthetic—soft rounded pill actions, crisp `#FFFFFF` surfaces, and disciplined cobalt-indigo accents—with a unified **Spatial Drafting Workbench**: a persistent, collapsible **Spec Drawer** (RFC-style requirements, back-of-the-envelope math, data model, and API contracts) docked beside an expansive architecture canvas, anchored by a bottom **Deterministic Gate Strip**.

## Colors

The system uses a **light-first** palette anchored in crisp white surfaces (`#FFFFFF` cards and nodes over a `#FBF8FC` / `#F6F2F7` canvas) with blueprint cobalt (`#004AC6` / `#2563EB`) for active canvas focus, selected nodes, and primary pill actions. Warm signal amber (the `warning` token) marks bottleneck annotations, stale-revision notices, the unverified-evaluator notice, and the PARTIAL verdict. `success`, `warning`, `error`, and `info` are semantic hues with fixed meanings (table below) and are never used decoratively.

| Meaning | Token | Note |
|---|---|---|
| PASS / PARTIAL / FAIL verdicts | `success` / `warning` / `error` | Text label and icon always accompany the color. |
| Deterministic gate satisfied; HTTP method tags | `success`; `info` | |
| HYPOTHETICAL chip (stress scenario) | `info` | Rendered by the application from `stress_scenario_id`, not from the question text. |
| Stale revision; unverified evaluator; bottleneck annotation | `warning` | |
| Static findings | none (neutral tokens only: `surface-container`, `outline-variant`, `on-surface-variant`) | Findings are facts, not verdicts: no status color, badge, or verdict icon. |

```yaml
colors:
  success: "#15803D"
  on-success: "#FFFFFF"
  success-container: "#DCFCE7"
  on-success-container: "#14532D"
  warning: "#B45309"
  on-warning: "#FFFFFF"
  warning-container: "#FEF3C7"
  on-warning-container: "#78350F"
  info: "#0369A1"
  on-info: "#FFFFFF"
  info-container: "#E0F2FE"
  on-info-container: "#0C4A6E"
  light:
    primary: "#004AC6"
    on-primary: "#FFFFFF"
    primary-container: "#2563EB"
    on-primary-container: "#EEEFFF"
    secondary: "#495C95"
    on-secondary: "#FFFFFF"
    secondary-container: "#ACBFFF"
    on-secondary-container: "#394C84"
    tertiary: "#943700"
    on-tertiary: "#FFFFFF"
    tertiary-container: "#BC4800"
    on-tertiary-container: "#FFEDE6"
    error: "#BA1A1A"
    on-error: "#FFFFFF"
    error-container: "#FFDAD6"
    on-error-container: "#93000A"
    background: "#FBF8FC"
    on-background: "#1B1B1E"
    surface: "#FBF8FC"
    surface-dim: "#DCD9DD"
    surface-bright: "#FBF8FC"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#F6F2F7"
    surface-container: "#F0EDF1"
    surface-container-high: "#EAE7EB"
    surface-container-highest: "#E4E1E6"
    on-surface: "#1B1B1E"
    surface-variant: "#DFE1F4"
    on-surface-variant: "#434655"
    outline: "#737686"
    outline-variant: "#C3C6D7"
    inverse-surface: "#303033"
    inverse-on-surface: "#F3F0F4"
    inverse-primary: "#B4C5FF"
  dark:
    primary: "#B4C5FF"
    on-primary: "#002A78"
    primary-container: "#2563EB"
    on-primary-container: "#EEEFFF"
    secondary: "#B4C5FF"
    on-secondary: "#182D63"
    secondary-container: "#33467E"
    on-secondary-container: "#A4B6F5"
    tertiary: "#FFB596"
    on-tertiary: "#581E00"
    tertiary-container: "#BC4800"
    on-tertiary-container: "#FFEDE6"
    error: "#FFB4AB"
    on-error: "#690005"
    error-container: "#93000A"
    on-error-container: "#FFDAD6"
    background: "#131316"
    on-background: "#E4E1E6"
    surface: "#131316"
    surface-dim: "#131316"
    surface-bright: "#39393C"
    surface-container-lowest: "#0E0E11"
    surface-container-low: "#1B1B1E"
    surface-container: "#1F1F22"
    surface-container-high: "#2A2A2D"
    surface-container-highest: "#353438"
    on-surface: "#E4E1E6"
    surface-variant: "#434655"
    on-surface-variant: "#C3C6D7"
    outline: "#8D90A0"
    outline-variant: "#434655"
    inverse-surface: "#E4E1E6"
    inverse-on-surface: "#303033"
    inverse-primary: "#0053DB"
    # Semantic hues for dark surfaces. The unscoped success/warning/info above are the
    # light-theme values (about 3:1 on dark surfaces) and must not be used as text there.
    success: "#6EE7B7"
    on-success: "#022C22"
    success-container: "#022C22"
    on-success-container: "#6EE7B7"
    warning: "#FCD34D"
    on-warning: "#451A03"
    warning-container: "#451A03"
    on-warning-container: "#FCD34D"
    info: "#7DD3FC"
    on-info: "#082F49"
    info-container: "#082F49"
    on-info-container: "#7DD3FC"
```

## Typography

A bold, technical three-role type system: **Space Grotesk** (`700`) for geometric section headings, **Commissioner** (`500` body, `600`–`700` titles/labels) for crisp, high-presence UI controls and spec prose, and **IBM Plex Mono** (`400`–`600`) for API routes, schema types, capacity formulas, revision hashes, and timers. All numerical metrics, QPS targets, and timers use `tabular-nums`.

```yaml
typography:
  display-lg:
    fontFamily: "Space Grotesk"
    fontSize: 36px
    fontWeight: 700
    lineHeight: 42px
    letterSpacing: -0.5px
  headline-lg:
    fontFamily: "Space Grotesk"
    fontSize: 24px
    fontWeight: 700
    lineHeight: 30px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "Space Grotesk"
    fontSize: 18px
    fontWeight: 700
    lineHeight: 24px
    letterSpacing: -0.1px
  headline-sm:
    fontFamily: "Space Grotesk"
    fontSize: 15px
    fontWeight: 700
    lineHeight: 22px
    letterSpacing: 0px
  title-md:
    fontFamily: "Commissioner"
    fontSize: 14px
    fontWeight: 700
    lineHeight: 20px
    letterSpacing: 0px
  title-sm:
    fontFamily: "Commissioner"
    fontSize: 13px
    fontWeight: 700
    lineHeight: 18px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Commissioner"
    fontSize: 15px
    fontWeight: 500
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Commissioner"
    fontSize: 14px
    fontWeight: 500
    lineHeight: 20px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Commissioner"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0.1px
  label-lg:
    fontFamily: "Commissioner"
    fontSize: 13px
    fontWeight: 700
    lineHeight: 18px
    letterSpacing: 0.1px
  label-md:
    fontFamily: "Commissioner"
    fontSize: 12px
    fontWeight: 700
    lineHeight: 16px
    letterSpacing: 0.2px
  label-sm:
    fontFamily: "Commissioner"
    fontSize: 11px
    fontWeight: 700
    lineHeight: 14px
    letterSpacing: 0.3px
  mono-md:
    fontFamily: "IBM Plex Mono"
    fontSize: 13px
    fontWeight: 600
    lineHeight: 18px
    letterSpacing: 0px
  mono-sm:
    fontFamily: "IBM Plex Mono"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 16px
    letterSpacing: 0px
  mono-xs:
    fontFamily: "IBM Plex Mono"
    fontSize: 11px
    fontWeight: 400
    lineHeight: 14px
    letterSpacing: 0px
```

## Layout & Spacing

Desktop-only split-pane workbench (`1280px+`) built around a thin `44px` top command bar, a `420px` collapsible **Spec Drawer** on the left for RFC-style scoping, schemas, and APIs, a full-bleed **Architecture Drafting Canvas** on the right, and a `32px` bottom **Deterministic Gate Strip**. Content inside the Spec Drawer is separated by `1px` horizontal hairline rules and generous vertical rhythm rather than nested bordered cards.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 12px
  gutter-lg: 16px
  gutter-xl: 24px
  section: 32px
  page-margin: 20px
```

## Elevation & Depth

Hierarchy is flat, architectural, and structural—relying on `1px` hairline dividers (`outline-variant`) and subtle tonal stepping (`surface-container-lowest` for the canvas well, `surface` for the spec drawer, `surface-container-low` for nodes and command surfaces). Drop shadows are omitted on inline spec blocks and reserved solely for floating canvas toolbars, command palettes, and node selection rings.

## Shapes

Approachable, refined geometry: `9999px` (`full`) for primary/secondary action buttons, status pills, and live connection dots; `8px` (`DEFAULT`) for architecture nodes, inputs, and spec blocks; `12px` (`lg`) for floating canvas toolbars and command palettes; `4px` (`sm`) for inline keycaps (`⌘K`) and HTTP verb tags.

```yaml
rounded:
  sm: 4px
  DEFAULT: 8px
  md: 10px
  lg: 12px
  xl: 16px
  full: 9999px
```

## Motion & Micro-interaction

Mechanical and immediate. Hover states, node snaps, and gate status transitions resolve in `90ms` with `ease-out`. Drawer toggles and command palettes enter in `160ms` with zero bounce. Nothing pulses or loops decoratively.

```yaml
motion:
  state-change:
    duration: 90ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 160ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 110ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Tone of voice:** Direct, analytical, and engineering-precise. Zero chatbot pleasantries or motivational filler.
- **Capitalisation:** Sentence case for section headings, actions, and spec labels. Uppercase is reserved for short labels that name a category or state: HTTP verbs (`GET`, `POST`, `PUT`), protocol tags (`gRPC`, `WS`), rubric verdicts (`PASS`, `PARTIAL`, `FAIL`), status chips and eyebrows (`DEEP DIVE`, `HYPOTHETICAL`, `EVIDENCE`, `STALE`), and node role labels (`SERVICE`, `EVENT BROKER`). Never for sentences or buttons.
- **Button and action labels:** Concrete verb phrases (`Ask interviewer`, `Add entity`, `Add component`, `Submit response`, `Review & finish`, `Confirm & evaluate`). Evaluation starts only from `Confirm & evaluate` in the submission review; no workbench label offers to run the judge on demand.
- **Numbers and units:** Explicit units (`QPS`, `ms`, `MB/s`, `GB/day`, `99.99%`) formatted with `tabular-nums`.
- **Evaluation content:** The scorecard shows criteria, statuses, evidence, static findings, and the evaluator label. Never a single numeric score, percentage, grade, or a headline that judges the design (use a neutral one such as "Evaluation completed"). PASS, PARTIAL, and FAIL appear as separate counts, never as a total.
- **Static findings:** A short factual sentence plus an artifact reference chip, with the caption "Facts computed by the app before the judge ran. They are not criteria and do not affect the outcome." No status color, badge, icon, or verdict word.
- **Reserved words:** "Verified" and "unverified" describe only the evaluator's calibration status, never a criterion. Verdict words (pass, fail, partial, score, correct, incorrect) appear only in the scorecard, never in interviewer text or the Deep Dive panel.
- **Interviewer text:** One question per turn.

## Components

Components are implemented in React from the tokens in this document and the screens in `docs/design/stitch/`. The Stitch HTML there is reference only. Build these families first: Badge (numeric, dot), Button (primary, icon, with icon), Table (standard, interactive, selectable), Tabs (horizontal, with icon), and the typography scale above. Match the states the screens show: default, hover, focus-visible, selected, disabled, loading, and error.

Then build the product-specific components, each in both themes and in every state it can have:

- **Selection Inspector:** one component for nodes and edges. The main fields are visible (role and label for a node; label for an edge) and the rest sit behind a collapsed "More details" disclosure, marked "Optional" (spec §6.8).
- **Disclosure (expander):** keyboard operable, used by the inspector and the editors.
- **Command palette and keycap:** `⌘K` and the other shortcuts in the shortcut map.
- **Status chips:** verdict (`PASS`, `PARTIAL`, `FAIL`), `HYPOTHETICAL` (`info`), `STALE` (`warning`), and the evaluator label (Verified or Unverified, with the "What does verified mean?" link). Text and icon always accompany color.
- **Artifact reference chip:** `type: id`, shared by evidence items, static findings, and the "Highlighted on canvas" line.
- **Evidence item:** reference chip, then the quoted excerpt.
- **Static finding row:** neutral surface, factual sentence, reference chip, no status.
- **Requirement-link chips:** `FR1`, `+ FR`, for the optional "Supports requirements" field on API operations.
- **Deep Dive panel:** probe list with progress, the active question card, the composer with draft, saved, submitting, and error states, and the retry, skip, and finish actions.
- **Edge legend:** solid, dashed, and dotted patterns, with the line "Arrows point from the caller or publisher to the receiver."
- **Save-state indicator and gate-strip segments:** saved, gate complete, graph valid, ready for submission, evaluation state, and Deep Dive state, kept distinct (spec §6.6).
- **Banners:** unverified evaluator and stale revision, both `warning`.

## Using this document in code

- **Tokens.** Colors, typography, spacing, radii, and motion in the YAML above are the source of truth. Expose them as semantic tokens (for example CSS variables). Components reference tokens, never raw values.
- **Themes.** `colors.light` and `colors.dark` are the two theme palettes. The unscoped `success`, `warning`, and `info` families are the light-theme values; `colors.dark` overrides all three (as it does `error`). Both themes must meet the same contrast and focus-visibility requirements.
- **Contrast.** Both themes meet WCAG 2.2 AA: 4.5:1 for text and 3:1 for UI components and meaningful graphics. A token-level test checks every text/background pair in both themes and fails the build below those ratios. Hairline dividers (`outline-variant`) are decorative; a boundary that is the only cue for a component uses `outline`. In the light theme `outline` is 4.3:1 on the page background, so it is for borders and never for text: secondary text uses `on-surface-variant`. Also in the light theme, `success` and `warning` used directly as text reach 4.5:1 on `surface`, `surface-container-lowest`, and `surface-container-low`, but only 4.3:1 on `surface-container`; on that surface and above, use a chip (`on-*-container` on `*-container`, about 8:1) instead of bare colored text.
- **No raw palette values.** Components never use Tailwind palette classes (`emerald-300`, `amber-950/80`, and similar) or hex values. The Stitch dark screens do, as a drafting shortcut; map each to the dark semantic token above.
- **Desktop only.** The layout targets 1280px and wider. There are no mobile layouts.
- **Meaning without color.** Edge types are encoded by line pattern and label, and verdicts and status chips carry text or an icon as well as color.
