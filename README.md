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

> **Status: pre-release (Milestone 3).** The URL Shortener vertical slice runs locally end to end — four phases, the architecture canvas, a Deep Dive, and an evidence-linked scorecard — against a real DeepSeek key. Real-Time Chat is in the catalog with its own board-reviewed calibration fixture set. Twitter Timeline is also in the catalog as an agent-drafted, not yet reviewed profile; it has an agent-authored Strong fixture draft and remaining fixture classes pending, and it ships `unverified`. Both problems completed the judge-calibration acceptance path with independent held-out fixtures: URL Shortener passed every automated gate except stability (its injection figure is the automated check only, and the §10.11 instruction-compliance review is still pending), Real-Time Chat also failed ordering and agreement through one incomplete judge run, and the product owner recorded the explicit decision to proceed with the default model labeled `unverified`. Every scorecard shows that label.

<p align="center">
  <img src="docs/media/hero.gif" width="880" alt="Animated recording of the Groundwork workbench: a five-node cached URL Shortener design is extended with a Click Events Queue, an Analytics Worker added through the role-first component picker, and a Click Aggregates store; three labeled connections are drawn, two of them asynchronous, and the full eight-node architecture ends with the Selection Inspector open on the Redirect API.">
</p>

<p align="center"><sub>Grow a cached redirect design into the full eight-node URL Shortener architecture: add an event queue, a worker, and an aggregate store, then connect the asynchronous analytics branch. Loops in about 11 seconds.</sub></p>

---

## Current scope

**Milestones 0–2** of the specification are implemented: a complete URL Shortener session — scoping, entities and API, architecture canvas, a minimal adaptive Deep Dive, submission review, and an evidence-anchored scorecard — running on a real provider (the key is stored and the model is chosen through a small CLI; there is no Settings screen until Milestone 4), with the evaluation either calibrated or explicitly labeled `unverified`. The catalog also offers Real-Time Chat and Twitter Timeline. Real-Time Chat's fixture set is board-reviewed, and URL Shortener and Real-Time Chat acceptance runs with independent held-out fixtures are recorded in the verified-model registry as `unverified` — the owner's recorded decision, with the stability findings that motivate it. Twitter Timeline is available for practice as an agent-drafted, not yet reviewed profile with an agent-authored Strong fixture draft and remaining fixture classes pending, so it is `unverified`; Twitter Timeline is an additional practice problem outside the V1 release requirements. Automated tests use a mocked LLM. The remaining milestones (the full three-problem catalog including Distributed Lock Service, export/restore, settings, hardening) are V1 roadmap.

## How it works

- **Structured work, not a chat.** Requirements, entities, APIs, and an architecture canvas are first-class artifacts. The interviewer and the judge read those artifacts, not a transcript alone.
- **Deterministic where it can be.** Gates, validation, persistence, state transitions, and evidence anchoring are ordinary code. A model is used only where judgment is needed, and its output is treated as untrusted.
- **Measured judge.** The evaluator is checked against hand-written calibration designs, and every scorecard names the evaluating model and whether it has been verified against that set — `verified` or `unverified` — so a result is never presented as more authoritative than it is.
- **Local and private.** Everything runs in one Docker container on your machine. You bring your own API key for the provider you choose; content is sent only to that provider, and only when you use an LLM feature.
- **Desktop only**, with light and dark themes.
- **Single-user by design.** No accounts, no hosted backend, no telemetry.

## One problem, three architectures

The same URL Shortener brief, drafted three ways. The Spec Drawer, canvas, and gate strip are the same workbench; the topology, roles, and edge semantics are the candidate's.

### Minimal

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/media/workbench-url-shortener-minimal-dark.png">
    <img src="docs/media/workbench-url-shortener-minimal-light.png" width="880" alt="Groundwork workbench for the URL Shortener problem: a Browser client connects to a Short Link API built with FastAPI, which reads and writes a PostgreSQL Link Store. The Spec Drawer shows the problem artifacts on the left and the gate strip runs along the bottom.">
  </picture>
</p>

<p align="center"><sub>Minimal: the synchronous baseline. Browser → Short Link API → Link Store, with no cache or asynchronous work.</sub></p>

### Read-optimized

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/media/workbench-url-shortener-read-optimized-dark.png">
    <img src="docs/media/workbench-url-shortener-read-optimized-light.png" width="880" alt="Groundwork workbench with a read-optimized URL Shortener design: a Web and Mobile Client goes through an Edge Cache to a Go Redirect API, which uses a replicated Redis Hot Code Cache and a PostgreSQL Link Store, while a Kafka click-events path runs asynchronously through an Analytics Worker into ClickHouse click aggregates.">
  </picture>
</p>

<p align="center"><sub>Read-optimized: an edge cache and Redis keep hot codes off the link store, while Kafka carries click events away from the redirect path.</sub></p>

### Sharded

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/media/workbench-url-shortener-sharded-dark.png">
    <img src="docs/media/workbench-url-shortener-sharded-light.png" width="880" alt="Groundwork workbench with a sharded URL Shortener design: an Envoy API Gateway consults an edge rate limiter and routes through a Go Shard Router, which serves a shard cache and two PostgreSQL link shards by hash range, while a Kafka Clickstream Bus feeds a Flink Stream Processor and a read-only Live Ops Console over SSE.">
  </picture>
</p>

<p align="center"><sub>Sharded: hash-range routing across two link shards, with an edge rate limiter and an isolated clickstream.</sub></p>

## Inspect every element

The canvas stays visible while the Selection Inspector edits the selected element in place. Nodes and edges share one inspector, so there is no second editing model to learn.

<p align="center">
  <img src="docs/media/inspector-node.png" width="880" alt="Light-theme Groundwork workbench with the Redirect API node selected. The Selection Inspector lists the node's role, technology, annotations, and outgoing connections.">
</p>

<p align="center"><sub>The inspector on a service node. Edge selection uses the same panel; see the <a href="docs/media/inspector-edge.png">dark edge-inspector capture</a>.</sub></p>

## Deep Dive, grounded in the canvas

The interviewer asks one question at a time and reads the design, not a chat transcript. A question that depends on a node highlights it on the canvas; the response composer stays anchored to the workbench.

<p align="center">
  <img src="docs/media/deep-dive.png" width="880" alt="Light-theme Groundwork workbench with the Deep Dive panel open. A hypothetical hot-link question asks how the edge and cache path keep one code at 5,000 redirects per second from overwhelming the link store. The Edge Cache and Hot Code Cache nodes are highlighted, a saved candidate answer is visible, and the response composer sits below it.">
</p>

<p align="center"><sub>A hypothetical hot-key probe, grounded in the capture's cache path; the question, the highlighted nodes, and the saved answer all come from the real session.</sub></p>

## The scorecard cites its evidence

Every verdict links to the artifact it came from. PASS and PARTIAL appear as separate counts; there is no single score. The evaluator is labeled `verified` or `unverified`, so a result is never presented as more authoritative than it is.

<p align="center">
  <img src="docs/media/scorecard-crop.png" width="880" alt="Evidence-linked scorecard for the read-optimized URL Shortener revision: rubric criteria with PASS and PARTIAL counts, cited artifact evidence, static findings, and an unverified evaluator label.">
</p>

<p align="center"><sub>Every criterion cites an artifact; the evaluator is unverified because its model entry has not met Groundwork's calibration gates. <a href="docs/media/scorecard.png">Open the full scorecard</a>.</sub></p>

## How this repository is built

Groundwork is built spec-first by AI agents coordinated in [Paperclip](https://github.com/paperclipai/paperclip), with a human owner approving plans, contracts, and merges. The specification is the single source of truth, and the experiment is how far a written spec can carry an agent team.

## Continuous integration

Every pull request, and every push to `main`, runs the GitHub Actions workflow in `.github/workflows/ci.yml`. It installs from the lockfiles and runs the same Make targets as local development: `make lint`, `make typecheck`, `make test`, `make build`, and `make calibration-check`. The test suite includes the OpenAPI snapshot drift check and the golden-file projection check, and no real provider calls run in CI (spec §15, §10.11).

Pull requests are also reviewed by CodeRabbit using `.coderabbit.yaml`, which points reviews at the `AGENTS.md` hard rules and their owning spec sections. CodeRabbit feedback is advisory and does not replace CI or board review; configuration changes go through the same pull-request flow.

## Repository layout

| Path | What it is |
| --- | --- |
| `docs/spec/spec.md` | The product and engineering specification (v3.15) |
| `docs/design/` | Design system and Stitch reference screens (light and dark) |
| `docs/media/` | Real captures of the running app and their manifest, used by this README |
| `docs/readme/` | README design assets: the light and dark Node-Graph G mark |
| `docs/walkthrough/` | Walkthrough material for Milestone 0 contract checks; seed for the URL Shortener calibration fixtures |
| `docs/deferred-static-analysis.md` | Static analysis deferred from V1, with permanent non-goals |
| `AGENTS.md` | Instructions for AI agents working in this repository |

---

## Running it

Prerequisites: Docker (for the container), or `uv`, `pnpm`, and Node for local
development.

```sh
# Single container (loopback only, persistent data and secret volumes)
docker compose up --build

# Local development (backend on :8000, Vite on :5173)
make install
make hooks   # after configuring owner.name and owner.email
make dev

# Provider key and model selection (no Settings screen until Milestone 4)
# deepseek-flash is the suggested registry model; deepseek-chat stays selectable as legacy.
make keys ARGS="set deepseek"          # hidden prompt, or append --stdin
make settings ARGS="set-active deepseek deepseek-flash"
make smoke-llm                          # one live gateway call
make smoke-clarification                # one live grounded Phase 1 question
make smoke-deep-dive                    # one live Deep Dive probe and follow-up
make counters                           # durable per-rule and normalization counts
make conformance                        # manual real-provider interviewer conformance run
```

`make counters` is read-only and counts only. `make conformance` writes a
versioned JSON and Markdown report under `calibration/reports/`; it is a manual
real-provider run and is never part of CI. See `calibration/README.md`.

The application is served at http://127.0.0.1:8000 (container) or
http://127.0.0.1:5173 (dev). `GET /api/health` reports liveness only. Data is
stored in `./data`; provider keys are stored one file per provider under
`./secrets/providers/`. Neither is committed. Keys are never written to
SQLite, logs, exports, or prompts; `make smoke-llm` prints the provider, model,
endpoint, and answer but never the key. See `docs/security-and-privacy.md`.

## License

Groundwork is licensed under the [Apache License, Version 2.0](LICENSE). Copyright and attribution notices are recorded in [NOTICE](NOTICE).
