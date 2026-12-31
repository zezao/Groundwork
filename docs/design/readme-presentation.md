# README visual presentation

**Task:** GRO-49, under GRO-47 (board-approved README polish).
**Author:** Designer.
**Implementers:** Technical Lead writes `README.md`; Frontend Engineer owns captures and derivatives.
**Status:** proposal for board review. No product code, spec, or `README.md` is changed by this task.

## 0. Decisions at a glance

- **Hero.** Centered vertical lockup: the existing Node-Graph G mark at 48 px, the `# Groundwork` heading, the one-line pitch, one CI badge, the pre-alpha status, then the real 11.5 s `hero.gif` at 880 px wide.
- **Gallery.** The three URL Shortener architectures, in order **minimal → read-optimized → sharded**, each full width at 880 px, each light/dark-paired through `<picture>`.
- **Supporting media.** One full-width Selection Inspector capture, one full-width Deep Dive capture, and the scorecard in a collapsed `<details>` until a real 16:10 crop exists.
- **Themes.** Only the six workbench stills are light/dark pairs. The GIF and the inspector, Deep Dive, and scorecard captures are single-theme and stay single-theme; no dark asset is fabricated.
- **Typography and rhythm.** GitHub's own type scale (one H1, H2 per section, H3 only for the three architectures), captions in `<sub>`, one image per section, no custom colors, no badge wall.
- **New files.** `docs/readme/groundwork-mark-light.svg`, `docs/readme/groundwork-mark-dark.svg`, and `docs/readme/readme-wireframe.html` (a marked design mockup). Real captures stay in `docs/media/`.

## 1. Fixed inputs and scope

Fixed by the existing identity and design system; do not redesign:

- The Node-Graph G mark and wordmark in `frontend/src/components/Wordmark.tsx`.
- The light and dark token sets in `docs/design/design-system.md`.
- The brand composition in `docs/design/stitch/light/groundwork_brand_identity_node_graph_g/`.
- The real captures and their generation script in `docs/media/` and `scripts/readme_media.mjs`.

In scope: section order, image selection, composition, dimensions, light/dark pairing, GIF storyboard and treatment, captions, alt text, and typography/imagery rhythm for the root README.

Out of scope: changing `README.md` (Technical Lead integrates it), changing product UI or the design system, editing `docs/media/` (GRO-48 output), and rewriting product copy beyond the visual sections called out in §5 and §10.2.

## 2. Platform constraints (GitHub README)

The README is rendered by GitHub, not by the app. These constraints drive the design:

| Constraint | Consequence for this design |
|---|---|
| Rendered content column is about 1012 px wide; images larger than the column scale down. | Standard image width is **880 px**; never exceed **960 px**. |
| GitHub owns the typeface. READMEs cannot load Space Grotesk, Commissioner, or IBM Plex Mono. | The wordmark is text in GitHub's heading face. The **mark** carries the brand; do not fake the wordmark with an image of text. |
| A safe HTML subset is allowed, including `<picture>`, `<source>`, `width`, `height`, `align`, `<sub>`, `<details>`, and `<summary>`. | Light/dark pairing uses `<picture>`; captions use `<sub>`; the scorecard uses `<details>`. |
| CSS, `style` attributes, custom fonts, and arbitrary classes are stripped. | No borders, shadows, or token colors are applied to README images. The captures supply their own surfaces. |
| Both themes are selected by `prefers-color-scheme`. | `<source media="(prefers-color-scheme: dark)">` swaps only where a real dark capture exists. |
| Images are a fixed file; README cannot crop or crop-to-fit. | The scorecard needs a real cropped derivative or a collapsed full image (§5.6). |
| The 2× PNGs already exist at 2880 px wide. | Use them as-is; do not re-export or downsample the committed originals. |

The visual identity therefore reaches the README through the mark, the real UI, and the order/rhythm of the page, not through custom fonts or colors.

## 3. Asset inventory

All paths are repository-relative. Dimensions are the committed pixels; CSS size is the 2× design size.

| Slot | File(s) | Theme | Pixels | CSS | Ratio | README display |
|---|---|---|---|---|---|---|
| Hero motion | `docs/media/hero.gif` | Light | 960 × 600, 11.5 s, 10 fps | 960 × 600 | 8:5 | 880 × 550 |
| Architecture 1 | `docs/media/workbench-url-shortener-minimal-light.png` / `-dark.png` | Light / dark pair | 2880 × 1800 each | 1440 × 900 | 8:5 | 880 × 550 |
| Architecture 2 | `docs/media/workbench-url-shortener-read-optimized-light.png` / `-dark.png` | Light / dark pair | 2880 × 1800 each | 1440 × 900 | 8:5 | 880 × 550 |
| Architecture 3 | `docs/media/workbench-url-shortener-sharded-light.png` / `-dark.png` | Light / dark pair | 2880 × 1800 each | 1440 × 900 | 8:5 | 880 × 550 |
| Inspector, node | `docs/media/inspector-node.png` | Light | 2880 × 1800 | 1440 × 900 | 8:5 | 880 × 550 |
| Inspector, edge | `docs/media/inspector-edge.png` | Dark | 2880 × 1800 | 1440 × 900 | 8:5 | Linked, not inline (see §5.4) |
| Deep Dive | `docs/media/deep-dive.png` | Light | 2880 × 1800 | 1440 × 900 | 8:5 | 880 × 550 |
| Scorecard | `docs/media/scorecard.png` | Light | **2880 × 7444** | 1440 × 3722 | 0.387 (tall) | Collapsed, 720 wide |
| Scorecard crop | `docs/media/scorecard-crop.png` (requested) | Light | 2880 × 1800 | 1440 × 900 | 8:5 | 880 × 550 |
| Hero mark | `docs/readme/groundwork-mark-light.svg` / `-dark.svg` | Light / dark pair | vector, 40 × 40 viewBox | — | 1:1 | 48 × 48 |

**Dimension discrepancy to fix in GRO-48's notes.** `docs/media/README.md` lists the scorecard output as `2880 × 3722 @2×`. The committed file is **2880 × 7444** (CSS 1440 × 3722). This document uses the measured size. Proposed resolution: correct that one row in the media README to `2880 × 7444 @2×`; do not change the image.

## 4. README wireframe

Section order, with the media slots marked. Dashed rules are `<hr>` (`---`); blank lines are the only spacing control available.

```text
┌──────────────────────────────────────────────────────────────┐
│                        [mark 48px]                           │  hero lockup
│                       Groundwork  (H1)                       │
│             one-line pitch, centered, bold                   │
│                     [CI badge]                               │
│  > Status: pre-alpha ... (blockquote, left aligned)          │
│                                                              │
│           ┌──────────────────────────────┐                   │
│           │   hero.gif  880 × 550        │                   │  hero media
│           └──────────────────────────────┘                   │
│              <sub>caption, centered</sub>                    │
└──────────────────────────────────────────────────────────────┘
──────────────────────────── <hr> ──────────────────────────────
## Portfolio scope              (text; existing copy)
## How it works                 (existing bullets; no image)
## One problem, three architectures   (one-sentence intro)
### Minimal
   [workbench-minimal light/dark]  880 × 550  + caption
### Read-optimized
   [workbench-read-optimized pair] 880 × 550  + caption
### Sharded
   [workbench-sharded pair]        880 × 550  + caption
## Inspect every element
   [inspector-node light]          880 × 550  + caption
      + inline text link to inspector-edge (dark)
## Deep Dive, grounded in the canvas
   [deep-dive light]               880 × 550  + caption
## The scorecard cites its evidence
   <details> full scorecard at 720 wide (until scorecard-crop.png exists)
## How this repository is built      (text)
## Continuous integration            (text)
## Repository layout                 (table)
──────────────────────────── <hr> ──────────────────────────────
## Running it                        (code blocks; no image)
## License
```

Rules that make the wireframe concrete:

- The hero occupies the first screen; the first text-only section starts after the hero.
- The three architectures are the **only** H3s on the page.
- Every image sits directly under an H2 or H3 with one sentence of context before it and one `<sub>` caption after it.
- No two image bands are adjacent without a heading or a sentence between them.
- The scorecard is the last media slot; operational sections after it are text-only.

## 5. Section-by-section specification

### 5.1 Hero

Order inside the hero:

1. Mark, centered, 48 × 48.
2. H1 `Groundwork`, centered. This keeps the page's single H1 and its anchor.
3. One-line pitch, centered and bold. Reuse the current pitch verbatim.
4. One CI badge, centered. This is the only badge.
5. Status blockquote, left aligned, immediately after the badge.
6. Hero GIF, centered at 880 px, with a `<sub>` caption.

Exact markup:

```md
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/readme/groundwork-mark-dark.svg">
    <img src="docs/readme/groundwork-mark-light.svg" width="48" height="48" alt="Groundwork Node-Graph G mark">
  </picture>
</p>

<h1 align="center">Groundwork</h1>

<p align="center"><strong>Practice system design interviews against an interviewer that reads your actual design.</strong></p>

<p align="center">
  <a href="https://github.com/zezao/Groundwork/actions/workflows/ci.yml"><img src="https://github.com/zezao/Groundwork/actions/workflows/ci.yml/badge.svg" alt="Continuous integration status"></a>
</p>

> **Status: pre-alpha.** The URL Shortener slice runs locally: scoping, entities and API, the architecture canvas, a bounded Deep Dive, submission review, and an evidence-linked scorecard. The wider catalog and settings arrive in later milestones.

<p align="center">
  <img src="docs/media/hero.gif" width="880" alt="Animated recording of the Groundwork workbench: a five-node cached URL Shortener design is extended with a Click Events Queue, an Analytics Worker added through the role-first component picker, and a Click Aggregates store; three labeled connections are drawn, two of them asynchronous, and the full eight-node architecture ends with the Selection Inspector open on the Redirect API.">
</p>

<p align="center"><sub>Grow a cached redirect design into the full eight-node URL Shortener architecture: add an event queue, a worker, and an aggregate store, then connect the asynchronous analytics branch. Loops in about 11 seconds.</sub></p>
```

Notes:

- The status copy above is the **recommended replacement** for the current "There is nothing to run yet" line, which contradicts the shipped captures and the Milestone 2 state. The Technical Lead owns the final wording.
- This is a **vertical** lockup: mark above the wordmark. The brand screen's horizontal lockup is not reproduced because GitHub owns the heading face and inline image alignment inside a heading is unreliable. The mark and the canonical spelling still carry the identity; the 48:32 mark-to-heading proportion approximates the brand screen's 44:32.
- The mark is a design asset exported from the existing component, not a redesign. Its semantic colors are listed in §6.3.
- The pitch and badge are centered because the hero is centered; body copy below returns to GitHub's left alignment.

### 5.2 Portfolio scope and how it works

Text only, in the current README order: `Portfolio scope`, then `How it works`. Keep the existing headings and bullets; no new image. The hero is intentionally the only media in the first screen, and the next image appears only after the page has explained what the product is and what the portfolio covers.

### 5.3 The three URL Shortener architectures

This is the gallery. It is ordered by increasing complexity because that is the story: a synchronous baseline, then caching and asynchronous analytics, then sharding.

Section intro (recommended copy):

```md
## One problem, three architectures

The same URL Shortener brief, drafted three ways. The Spec Drawer, canvas, and gate strip are the same workbench; the topology, roles, and edge semantics are the candidate's.
```

Each architecture uses an H3 and one light/dark pair:

```md
### Minimal

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/media/workbench-url-shortener-minimal-dark.png">
    <img src="docs/media/workbench-url-shortener-minimal-light.png" width="880" alt="Groundwork workbench for the URL Shortener problem: a Browser client connects to a Short Link API built with FastAPI, which reads and writes a PostgreSQL Link Store. The Spec Drawer shows the problem artifacts on the left and the gate strip runs along the bottom.">
  </picture>
</p>

<p align="center"><sub>Minimal: the synchronous baseline. Browser → Short Link API → Link Store, with no cache or asynchronous work.</sub></p>
```

```md
### Read-optimized

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/media/workbench-url-shortener-read-optimized-dark.png">
    <img src="docs/media/workbench-url-shortener-read-optimized-light.png" width="880" alt="Groundwork workbench with a read-optimized URL Shortener design: a Web and Mobile Client goes through an Edge Cache to a Go Redirect API, which uses a replicated Redis Hot Code Cache and a PostgreSQL Link Store, while a Kafka click-events path runs asynchronously through an Analytics Worker into ClickHouse click aggregates.">
  </picture>
</p>

<p align="center"><sub>Read-optimized: an edge cache and Redis keep hot codes off the link store, while Kafka carries click events away from the redirect path.</sub></p>
```

```md
### Sharded

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/media/workbench-url-shortener-sharded-dark.png">
    <img src="docs/media/workbench-url-shortener-sharded-light.png" width="880" alt="Groundwork workbench with a sharded URL Shortener design: an Envoy API Gateway consults an edge rate limiter and routes through a Go Shard Router, which serves a shard cache and two PostgreSQL link shards by hash range, while a Kafka Clickstream Bus feeds a Flink Stream Processor and a read-only Live Ops Console over SSE.">
  </picture>
</p>

<p align="center"><sub>Sharded: hash-range routing across two link shards, with an edge rate limiter and an isolated clickstream.</sub></p>
```

The captions are deliberately one line. The alt text carries the detail so the page does not read as three near-identical walls of words.

### 5.4 Selection Inspector

One full-width capture, because the inspector is a detail surface and needs the resolution. The dark edge capture is linked, not inlined, to keep the page from doubling every detail state.

Recommended copy and markup:

```md
## Inspect every element

The canvas stays visible while the Selection Inspector edits the selected element in place. Nodes and edges share one inspector, so there is no second editing model to learn.

<p align="center">
  <img src="docs/media/inspector-node.png" width="880" alt="Light-theme Groundwork workbench with the Redirect API node selected. The Selection Inspector lists the node's role, technology, annotations, and outgoing connections.">
</p>

<p align="center"><sub>The inspector on a service node. Edge selection uses the same panel; see the <a href="docs/media/inspector-edge.png">dark edge-inspector capture</a>.</sub></p>
```

The link text is descriptive; the linked PNG keeps its own file and is not re-captioned.

### 5.5 Deep Dive

One full-width light capture. It is the only image that shows the interviewer panel, so it stays isolated between two text sections.

```md
## Deep Dive, grounded in the canvas

The interviewer asks one question at a time and reads the design, not a chat transcript. A question that depends on a node highlights it on the canvas; the response composer stays anchored to the workbench.

<p align="center">
  <img src="docs/media/deep-dive.png" width="880" alt="Light-theme Groundwork workbench with the Deep Dive panel open. A hypothetical hot-link question asks how the edge and cache path keep one code at 5,000 redirects per second from overwhelming the link store. The Edge Cache and Hot Code Cache nodes are highlighted, a saved candidate answer is visible, and the response composer sits below it.">
</p>

<p align="center"><sub>A hypothetical hot-key probe, grounded in the capture's cache path; the question, the highlighted nodes, and the saved answer all come from the real session.</sub></p>
```

### 5.6 Scorecard

The committed scorecard is 2880 × 7444 (ratio 0.387). At 880 px wide it would be about 2274 px tall and would dominate the page. Use the collapsed full capture now, and switch to the real crop when it exists.

Preferred markup once `docs/media/scorecard-crop.png` is produced:

```md
## The scorecard cites its evidence

Every verdict links to the artifact it came from. PASS and PARTIAL appear as separate counts; there is no single score. The evaluator is labeled `verified` or `unverified`, so a result is never presented as more authoritative than it is.

<p align="center">
  <img src="docs/media/scorecard-crop.png" width="880" alt="Evidence-linked scorecard for the read-optimized URL Shortener revision: rubric criteria with PASS and PARTIAL counts, cited artifact evidence, static findings, and an unverified evaluator label.">
</p>

<p align="center"><sub>Every criterion cites an artifact; the evaluator is unverified because the active model is not in the calibration registry. <a href="docs/media/scorecard.png">Open the full scorecard</a>.</sub></p>
```

Fallback until the crop exists:

```md
## The scorecard cites its evidence

Every verdict links to the artifact it came from. PASS and PARTIAL appear as separate counts; there is no single score. The evaluator is labeled `verified` or `unverified`, so a result is never presented as more authoritative than it is.

<details>
<summary><strong>Open the full scorecard</strong> (unverified evaluator)</summary>

<p align="center">
  <img src="docs/media/scorecard.png" width="720" alt="Evidence-linked scorecard for the read-optimized URL Shortener revision: rubric criteria with PASS and PARTIAL counts, cited artifact evidence, static findings, and an unverified evaluator label.">
</p>

</details>

<p align="center"><sub>Every criterion cites an artifact; the evaluator is unverified because the active model is not in the calibration registry.</sub></p>
```

Do not display the full 7444 px image at 880 px wide. The `<details>` keeps the page scannable and the full evidence one click away.

### 5.7 Operational sections

`How this repository is built`, `Continuous integration`, `Repository layout`, `Running it`, and `License` stay text-only. Add a single `<hr>` before `Running it` to separate the product story from the operator instructions. Do not add decorative dividers between every section; GitHub already spaces headings.

## 6. Light/dark pairing

### 6.1 Pairing rules

| Slot | Pairing | Rule |
|---|---|---|
| Hero GIF | Light only | Motion is the point; a static dark poster would lose the interaction. The dark architecture captures below cover the dark theme. |
| Minimal | Light / dark | `<picture>` swap. |
| Read-optimized | Light / dark | `<picture>` swap. |
| Sharded | Light / dark | `<picture>` swap. |
| Inspector node | Light only | The dark counterpart is the *edge* capture, a different subject; do not present them as a same-view pair. |
| Inspector edge | Dark only | Linked from the node caption. |
| Deep Dive | Light only | No dark capture exists; do not invent one. |
| Scorecard | Light only | No dark capture exists; do not invent one. |

### 6.2 `<picture>` pattern

Use exactly this shape for the three architecture pairs. The light image is the fallback; the dark source is chosen only by the viewer's OS/browser preference.

```html
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/media/workbench-url-shortener-read-optimized-dark.png">
    <img src="docs/media/workbench-url-shortener-read-optimized-light.png" width="880" alt="...">
  </picture>
</p>
```

Do not use JavaScript, a theme toggle, or two inline images. GitHub does not run scripts in READMEs.

### 6.3 Mark variants

The mark is the only drawn element in the README. It uses the existing component geometry and the semantic token values, not new colors:

| Part | Light token | Dark token |
|---|---|---|
| Chip | `light.primary` `#004AC6` | `dark.primary` `#B4C5FF` |
| G stroke | `light.on-primary` `#FFFFFF` | `dark.on-primary` `#002A78` |
| Accent dot | `light.secondary-container` `#ACBFFF` | `dark.secondary-container` `#33467E` |
| Inner dot | `light.on-primary` `#FFFFFF` | `dark.on-primary` `#002A78` |

Geometry is copied exactly from `frontend/src/components/Wordmark.tsx`: 40 × 40 viewBox, `rx="10"`, the same path, `stroke-width="3.4"`, circles at (27, 13) and (21, 20) with `r="3.3"`. The two SVGs are exports, not a redesign.

## 7. Hero GIF treatment

### 7.1 What the asset is

- `docs/media/hero.gif`, 960 × 600, 8:5, 11.5 s, 10 fps, 115 frames, 128 colors, about 3.9 MB, light theme.
- Captured at a 1600 × 1000 viewport at 1×, then downscaled to 960 px; the source is the real app, driven by Playwright.
- It is a real interaction: start from a cached synchronous core, add three components through the role palette and the role-first picker, connect three labeled edges with the inspector open, and end on the full eight-node design. It is not a mockup and must never be presented as one.

### 7.2 Framing and sizing

- Display at **880 px wide** (550 px tall). Do not go below 800 px; the cursor and the gate strip stop reading. 960 px is the absolute maximum.
- Center it. No border, shadow, or background plate: GitHub cannot style it, and the app's own light surface is the frame.
- Put it immediately after the status; it is the first product evidence on the page.
- The GIF is light-only. In dark mode it is a bright rectangle, which is acceptable for a motion hero and is why the dark architecture captures sit directly below in the gallery. If the board rejects the bright slab, request a dark-theme GIF; do not recolor or invert the light one.

### 7.3 Storyboard (8–12 s loop)

Timings are approximate and derived from the interaction script in `scripts/readme_media.mjs`. Verify against the file before final caption approval.

| Time | Beat | What must read on GitHub |
|---|---|---|
| 0.0–1.1 s | Idle on the five-node cached synchronous core at 1600 × 1000: Browser → Edge Cache → Redirect API, with the Hot Code Cache and Link Store. | A real complex design, not a blank canvas or title card. |
| 1.1–2.8 s | Add **Click Aggregates** from the role palette, set its ClickHouse metadata, and Fit View. | The data sink of the analytics branch is visible. |
| 2.8–4.3 s | Add **Click Events Queue** from the palette, set its Kafka metadata, and Fit View. | The queue lands below the API with the inspector still open. |
| 4.3–6.2 s | Open the role-first picker and add **Analytics Worker**, then Fit View. | The picker shows where non-compact roles come from. |
| 6.2–8.0 s | Drag Redirect API → Click Events Queue, label it **publish click event**, and set **Async**. | The first dashed edge starts the asynchronous path. |
| 8.0–9.7 s | Drag Click Events Queue → Analytics Worker, label it **consume events**, and set **Async**. | The queue-to-worker handoff reads as a real pipeline. |
| 9.7–11.5 s | Drag Analytics Worker → Click Aggregates, label it **upsert daily counts**, set **Sync**, reselect Redirect API, Fit View, and hold. | Eight nodes, seven labeled edges, the inspector open on the central service, and the satisfied gate all rest together. |

Because the GIF loops, the final frame must be a clean resting composition. It is: eight nodes, seven labeled edges, inspector open on the Redirect API, gate satisfied.

### 7.4 Caption and fallback

- Caption: the two-sentence `<sub>` in §5.1. It names the action and the payoff, not the pixels.
- Alt text: the animated description in §5.1. Start with "Animated recording" so assistive technology users know not to expect a still.
- Fallback: if the GIF fails to load, the alt text still communicates the interaction, and the read-optimized light still is the next image on the page. Do not add a second "poster" image above the gallery.
- Weight: about 3.9 MB is under GitHub's 10 MB per-file limit and already downscaled from the 1600 px capture. If the first screen still needs to be lighter, re-encode at 8 fps or 800 × 500, keeping 8–12 s and the cursor legible.

## 8. Typography and imagery rhythm

### 8.1 Type scale on GitHub

| Role | README mechanism | Rule |
|---|---|---|
| Page title | `<h1 align="center">` | One only, `Groundwork`. |
| Section heading | `##` | Sentence case, no trailing punctuation. |
| Architecture variant | `###` | Only the three architecture names. |
| Pitch | `<p align="center"><strong>` | One sentence; the only bold body line. |
| Caption | `<p align="center"><sub>` | One line; sentence case; ends with a period. |
| Body | plain paragraphs | Two to four lines; no walls of text. |
| Interface terms | `` `code` `` | Only for real labels such as `verified`, `unverified`, `PASS`, `PARTIAL`. |
| Divider | `---` | Two uses only: after the hero, and before `Running it`. |

GitHub supplies the muted caption color and the code styling. The design does not set text colors, font families, or sizes.

### 8.2 Imagery rhythm

- One image per section. The hero is one section; each architecture is one H3; the inspector, Deep Dive, and scorecard each own an H2.
- Every image band is headed by one sentence of context before the image and one `<sub>` caption after it. Do not stack two images with no text between them.
- Keep all captions to a single line at 880 px so the page keeps a steady vertical beat: heading, sentence, image, caption.
- The page has six visible media bands (hero GIF, three architectures, inspector, Deep Dive) plus the collapsed scorecard. That is the ceiling; do not add the edge inspector, a logo wall, or a diagram.
- The only saturated color on the page comes from the mark and the real captures. The README adds no color of its own; the scorecard's amber PARTIAL and unverified notices are part of the real UI and must not be recolored or overlaid.
- Do not put screenshots in a table. GitHub table styling would add borders that the design system does not use on the page.

### 8.3 Badges

- Keep exactly one badge: the existing CI status badge, centered under the pitch.
- Do not add version, license, provider, or "built with" badges. They would introduce colors and a visual weight the design system does not use.
- If the board wants a status badge, use the existing text status instead; a colored badge is not worth a new color exception.

## 9. Captions and alt text (copy deck)

Use these strings verbatim. Light and dark variants share the same caption and alt text because only the theme changes, not the content.

| File(s) | Caption | Alt text |
|---|---|---|
| `hero.gif` | Grow a cached redirect design into the full eight-node URL Shortener architecture: add an event queue, a worker, and an aggregate store, then connect the asynchronous analytics branch. Loops in about 11 seconds. | Animated recording of the Groundwork workbench: a five-node cached URL Shortener design is extended with a Click Events Queue, an Analytics Worker added through the role-first component picker, and a Click Aggregates store; three labeled connections are drawn, two of them asynchronous, and the full eight-node architecture ends with the Selection Inspector open on the Redirect API. |
| `workbench-url-shortener-minimal-{light,dark}.png` | Minimal: the synchronous baseline. Browser → Short Link API → Link Store, with no cache or asynchronous work. | Groundwork workbench for the URL Shortener problem: a Browser client connects to a Short Link API built with FastAPI, which reads and writes a PostgreSQL Link Store. The Spec Drawer shows the problem artifacts on the left and the gate strip runs along the bottom. |
| `workbench-url-shortener-read-optimized-{light,dark}.png` | Read-optimized: an edge cache and Redis keep hot codes off the link store, while Kafka carries click events away from the redirect path. | Groundwork workbench with a read-optimized URL Shortener design: a Web and Mobile Client goes through an Edge Cache to a Go Redirect API, which uses a replicated Redis Hot Code Cache and a PostgreSQL Link Store, while a Kafka click-events path runs asynchronously through an Analytics Worker into ClickHouse click aggregates. |
| `workbench-url-shortener-sharded-{light,dark}.png` | Sharded: hash-range routing across two link shards, with an edge rate limiter and an isolated clickstream. | Groundwork workbench with a sharded URL Shortener design: an Envoy API Gateway consults an edge rate limiter and routes through a Go Shard Router, which serves a shard cache and two PostgreSQL link shards by hash range, while a Kafka Clickstream Bus feeds a Flink Stream Processor and a read-only Live Ops Console over SSE. |
| `inspector-node.png` | The inspector on a service node. Edge selection uses the same panel; see the dark edge-inspector capture. | Light-theme Groundwork workbench with the Redirect API node selected. The Selection Inspector lists the node's role, technology, annotations, and outgoing connections. |
| `inspector-edge.png` | (Linked only; no inline caption.) | Dark-theme Groundwork workbench with the asynchronous Kafka connection from the Redirect API to the Click Events Queue selected. The Selection Inspector lists the interaction pattern, protocol, and purpose. |
| `deep-dive.png` | A hypothetical hot-key probe, grounded in the capture's cache path; the question, the highlighted nodes, and the saved answer all come from the real session. | Light-theme Groundwork workbench with the Deep Dive panel open. A hypothetical hot-link question asks how the edge and cache path keep one code at 5,000 redirects per second from overwhelming the link store. The Edge Cache and Hot Code Cache nodes are highlighted, a saved candidate answer is visible, and the response composer sits below it. |
| `scorecard.png` | Every criterion cites an artifact; the evaluator is unverified because the active model is not in the calibration registry. | Evidence-linked scorecard for the read-optimized URL Shortener revision: rubric criteria with PASS and PARTIAL counts, cited artifact evidence, static findings, and an unverified evaluator label. |
| `scorecard-crop.png` (requested) | Every criterion cites an artifact; the evaluator is unverified because the active model is not in the calibration registry. Open the full scorecard. | Evidence-linked scorecard for the read-optimized URL Shortener revision: rubric criteria with PASS and PARTIAL counts, cited artifact evidence, static findings, and an unverified evaluator label. |
| `groundwork-mark-{light,dark}.svg` | (No caption; the H1 follows.) | Groundwork Node-Graph G mark. |

Caption versus alt: the caption adds editorial context; the alt describes the capture for someone who cannot see it. Do not put the caption in `alt`, and do not repeat the alt in the caption.

## 10. Handoff to the Technical Lead

### 10.1 Exact media, in order

1. `docs/readme/groundwork-mark-light.svg` / `-dark.svg` — hero mark, 48 × 48, `<picture>` pair.
2. `docs/media/hero.gif` — hero motion, 880 px, light only.
3. `docs/media/workbench-url-shortener-minimal-light.png` / `-dark.png` — 880 px pair.
4. `docs/media/workbench-url-shortener-read-optimized-light.png` / `-dark.png` — 880 px pair.
5. `docs/media/workbench-url-shortener-sharded-light.png` / `-dark.png` — 880 px pair.
6. `docs/media/inspector-node.png` — 880 px; link `inspector-edge.png`.
7. `docs/media/deep-dive.png` — 880 px.
8. `docs/media/scorecard.png` — collapsed `<details>` at 720 px until `scorecard-crop.png` exists.

### 10.2 Recommended copy for the visual sections

- Hero pitch: keep the existing sentence.
- Status: replace "There is nothing to run yet" with the runnable URL Shortener status in §5.1.
- Gallery intro: `## One problem, three architectures` plus the one sentence in §5.3.
- Inspector intro: `## Inspect every element` plus the two sentences in §5.4.
- Deep Dive intro: `## Deep Dive, grounded in the canvas` plus the two sentences in §5.5.
- Scorecard intro: `## The scorecard cites its evidence` plus the intro paragraph in §5.6.
- Captions and alt: the copy deck in §9.

### 10.3 Capture gaps and requests

| Gap | Impact | Proposed resolution | Owner |
|---|---|---|---|
| `scorecard.png` is 2880 × 7444, too tall for a full-width README band. | Without a crop, the page must use a collapsed full image. | Produce `docs/media/scorecard-crop.png`: a real 2880 × 1800 (8:5) top crop of `scorecard.png` showing the header, PASS/PARTIAL counts, and at least two criteria with evidence. No synthetic content. | Frontend Engineer (GRO-48) |
| `docs/media/README.md` says the scorecard is 2880 × 3722; the file is 2880 × 7444. | A dimension error misleads anyone laying out the README. | Correct that row to `2880 × 7444 @2×` (CSS 1440 × 3722) in the media README; leave the image untouched. | Frontend Engineer / Technical Lead |
| Deep Dive and scorecard have no dark captures; the GIF is light-only. | Dark-mode readers see three single-theme images. | Accept it: only the architecture trio is paired, and pairing is not faked. If the board wants full pairing, request `deep-dive-dark.png`, `scorecard-dark.png`, and a dark GIF. | Board decision / Frontend Engineer |
| `hero.gif` is about 3.9 MB after downscaling to 960 × 600. | First-screen weight on GitHub. | No action; the complex cut is already scaled for the README. Optional re-encode at 8 fps or 800 × 500 if weight still matters. | Frontend Engineer |
| The hero wordmark renders in GitHub's heading face, not Space Grotesk. | The wordmark is not pixel-identical to the in-app brand lockup. | Keep the text H1 for accessibility and platform fit; the mark carries the identity. If the board wants the exact lockup, export a horizontal SVG lockup from `Wordmark.tsx` as a design asset and use it in place of the H1 + mark. | Board decision / Designer |

### 10.4 Definition of done for the README integration

- All eight media slots in §10.1 are present, in order, at the specified widths.
- Every image has the alt text in §9; every inline image has the caption in §9.
- The three architecture pairs swap correctly under `prefers-color-scheme: dark`.
- The page has one H1, one CI badge, and no new color values or badges.
- The scorecard is collapsed or cropped; it is never shown at full width.
- No screenshot is described as a mockup, and the design mockup is not shipped in the README.

## 11. Gaps and questions raised on the issue

1. **Scorecard size mismatch** between `docs/media/README.md` and the committed PNG. Proposed resolution in §10.3; do not guess which number the layout should trust — use the measured 2880 × 7444.
2. **Stale status line** in the current README ("There is nothing to run yet") versus the shipped captures. Proposed replacement in §5.1. This is a copy decision for the Technical Lead, not a design decision.
3. **Scorecard crop** is the only requested derivative; without it the fallback is a collapsed full image, which is acceptable but less scannable.
4. **Single-theme captures** are intentional and documented; they are not a defect and should not be "fixed" by inventing dark screenshots.
