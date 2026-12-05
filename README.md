# Groundwork

Practice system design interviews against an interviewer that reads your actual design.

Groundwork is a local-first, bring-your-own-key web app. You work through a problem in four phases (scoping, entities and API, high-level design, evaluation). Along the way an adaptive interviewer asks follow-up questions grounded in the architecture you drew, and at the end you get a scorecard where every judgment links back to evidence in your own work.

> **Status: pre-alpha.** The specification and design are complete; implementation is just starting. There is nothing to run yet.

## How it works

- **Structured work, not a chat.** Requirements, entities, APIs, and an architecture canvas are first-class artifacts. The interviewer and the judge read those artifacts, not a transcript alone.
- **Deterministic where it can be.** Gates, validation, persistence, and state transitions are ordinary code. A model is used only where judgment is needed, and its output is treated as untrusted.
- **Measured judge.** The evaluator is checked against hand-written calibration designs, and the scorecard says whether the model that produced it has been verified.
- **Local and private.** Everything runs in one Docker container on your machine. You bring your own API key for the provider you choose; content is sent only to that provider, and only when you use an LLM feature.
- **Desktop only**, with light and dark themes.

## How this repository is built

Groundwork is built spec-first by AI agents coordinated in [Paperclip](https://github.com/paperclipai/paperclip), with a human owner approving plans, contracts, and merges. The specification is the single source of truth, and the experiment is how far a written spec can carry an agent team.

| Path | What it is |
|---|---|
| `docs/spec/spec.md` | The product and engineering specification |
| `docs/design/` | Design system and Stitch reference screens (light and dark) |
| `AGENTS.md` | Instructions for AI agents working in this repository |

## Running it

Setup instructions will be added when the foundation milestone is complete.

## License

To be decided before the first public release.
