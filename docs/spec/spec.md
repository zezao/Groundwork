# Groundwork — Product & Implementation Specification

**Brand wordmark:** Groundwork
**Canonical product name:** Groundwork
**Document status:** V1 implementation baseline — desktop-only; light and dark themes; multi-provider LLM gateway (LiteLLM); judge calibration gate
**Revision:** v3.16
**Last updated:** January 1, 2027

---

## 0. Document conventions

Each cross-cutting rule is defined in exactly one section. Every other section links to that section instead of restating the rule. If two passages ever disagree, the authoritative section below wins and the other passage is a defect to fix.

| Rule | Authoritative section |
|---|---|
| Node and edge fields, independence of those fields, `GraphDocument` / `GraphLayout` / `GraphContextProjection`, hashing, and staleness | §8.3 |
| Deep Dive state machine and recovery | §5.6 |
| LLM gateway, provider registry, LiteLLM transport, structured-output capability tiers, supply-chain rules | §10.1 |
| Validation tiers (structural / lint / semantic) and evidence anchoring | §10.10 |
| Judge calibration, fixtures, and verified-model registry | §10.11 |
| Provider credentials and the key store | §11 |
| Supported viewports (desktop only) | §6.3 |
| Edge direction convention | §8.3 |
| `DesignContextProjection` (the single deterministic, versioned model input for interviewer and judge) and its golden tests | §8.5 |
| Evidence excerpt normalization and anchoring | §10.10 |
| Which spec sections an implementing agent reads (spec slices) | §17.6 |

---

## 1. Product overview

Groundwork is a **local-first, self-hostable system design interview practice application**. It guides an engineer through a structured system design interview, captures the candidate's work as concrete design artifacts, and evaluates those artifacts using deterministic validation and evidence-linked LLM judging.

Groundwork is deliberately more structured than a general-purpose chatbot. Candidates do not simply discuss a design in a chat window: they clarify an ambiguous problem, document requirements, identify core entities, define an API, draw an architecture, reason through deep dives, and receive a rubric-based evaluation of their actual work.

The application runs locally in one Docker container. The user owns their practice data and supplies their own API key for the LLM provider of their choice (DeepSeek is the provider the project is developed and verified against). Groundwork does not require an account, hosted backend, telemetry service, or external database.

### One-line summary

Practice a complete system design interview: scope the problem, model the domain, define the interface, draw and refine the architecture, then receive evidence-linked feedback—all in a locally hosted application.

### Product name and identity

- The product's canonical name, including code, documentation, package names, and repository references, is **Groundwork**.
- The canonical wordmark is **Groundwork**. Do not use `GroundWork` as the spelling in product copy, documentation, or UI text.
- The selected logo direction is **Direction 2 — Node-Graph G** from the supplied logo comparison: a compact geometric `G` mark built from connected nodes/segments. Refine it for clarity at small sizes and provide full-color, monochrome, and app-icon variants. Do not reopen the other logo directions unless the human product owner requests it.
- The repository, package, and container identifiers should use lowercase `groundwork`.

## 2. Goals and non-goals

### Goals

1. Reproduce a realistic, structured system design interview workflow.
2. Make the candidate's work explicit and inspectable through structured artifacts.
3. Encourage iterative design: early artifacts are intentionally lightweight and can be enriched as the candidate learns more.
4. Provide a context-aware AI interviewer that generates Deep Dive questions from the candidate's actual requirements, artifacts, and architecture.
5. Evaluate the candidate's reasoning and design against a problem-specific rubric, not against a single canonical diagram.
6. Make every evaluation traceable to the exact submitted revision and the artifacts that support it.
7. Keep practice data local, portable, and under the user's control.
8. Provide a polished, cohesive engineering workbench based on the supplied Google Stitch design references.
9. Keep workflow control, validation, persistence, and evidence checks deterministic; use the LLM for clarification, adaptive interviewing, and qualitative judgment.
10. Make the quality of AI judgment measurable: exercise the evaluation pipeline against checked-in calibration fixtures with human-authored expectations, and disclose in the UI whether the evaluating model has been verified (§10.11).
11. Stay provider-agnostic behind one gateway: DeepSeek is the development default, and other providers and models can be configured without code changes (§10.1, §11).

### Non-goals for V1

- A generic chatbot or unrestricted AI design generator.
- A hosted, multi-tenant SaaS product.
- Multi-user collaboration or simultaneous editing.
- A general-purpose diagramming product intended to replace Miro, Excalidraw, or similar tools.
- Exact-match grading against a reference architecture.
- A general-purpose autonomous multi-agent runtime, tool-using agent framework, or user-programmable agent platform inside the shipped application. Groundwork's interviewer is a bounded, application-orchestrated LLM workflow, not an unrestricted autonomous agent.
- Guaranteed evaluation quality for every provider and model. Groundwork reports calibrated results for the models listed in the verified-model registry (§10.11); any other configured model is explicitly labeled unverified.
- Mobile, tablet, touch-first, or narrow-viewport layouts. V1 is desktop-only (§6.3).
- Microservices, Redis, Kafka, Celery, or a separate worker deployment for Groundwork itself.
- Automatic grading merely because a candidate finishes or leaves a session.

Paperclip is a development-time orchestration tool. It is not part of Groundwork's runtime architecture.

## 3. Product principles

### 3.1 Artifacts over chat

The primary output of a session is a set of structured artifacts: requirements, assumptions, estimates, entities, API contracts, architecture nodes and edges, deep-dive notes, and decisions. Conversation supports the process but does not replace these artifacts.

### 3.2 Deterministic first

Use ordinary application code for objective checks, persistence, graph validation, evidence validation, and state transitions. Use an LLM only where interpretation or qualitative judgment is necessary. Checks on model output are classified by what code can actually prove (structural, lint, or semantic), and this specification never presents a semantic check as deterministic (§10.10).

### 3.3 Progressive detail

Candidates should not be forced to fully specify every entity, field, endpoint, or infrastructure component before they understand the problem. Artifacts begin as a useful first draft and can gain detail during later phases. The architecture canvas is role-first: a candidate can express a responsibility before committing to a technology. Entry effort is a design constraint, not polish: defaults, progressive disclosure, and keyboard-first entry are specified in §6.8.

### 3.4 Evaluate reasoning, not diagram conformity

A candidate may produce a defensible design that differs substantially from the reference solution. The judge evaluates requirement coverage, correctness, trade-offs, bottlenecks, and failure handling—not visual similarity to a canonical graph.

### 3.5 Preserve history

An evaluation applies to an immutable submitted revision. Subsequent edits never rewrite the original snapshot or scorecard.

### 3.6 Be explicit about privacy

Practice data is stored locally. When the user invokes an LLM-powered feature, the relevant prompt and artifacts are transmitted to the configured provider. The interface must disclose this clearly.

### 3.7 The interviewer is adaptive but bounded

The LLM may interpret candidate artifacts and formulate contextual questions, but it does not control application state. Backend code owns probe budgets, allowed transitions, persistence, artifact-reference validation, and completion. Model output is untrusted until validated.

### 3.8 The interviewer is not the judge

The interviewer facilitates reasoning and asks follow-up questions; it does not assign scores, reveal rubric verdicts, or declare the candidate's design correct or incorrect. The separate evaluation phase assesses the immutable submitted work.

### 3.9 Judge quality is measured, not assumed

An evidence-linked scorecard looks authoritative whether or not its verdicts are good. Groundwork therefore treats the judge as a component with a measured quality bar: calibration fixtures with human-authored expectations, repeatability checks, and a visible verified/unverified label for the evaluating model (§10.11).

---

## 4. The interview framework

Groundwork uses four application phases, based on the general delivery sequence described in [Hello Interview's System Design Delivery Framework](https://www.hellointerview.com/learn/system-design/in-a-hurry/delivery): requirements, core entities, API/system interface, optional data flow, high-level design, and deep dives. Groundwork groups that sequence into four phases. The fourth phase is evaluation rather than another candidate design activity.

### Phase 1 — Problem & Scoping

**Purpose:** Turn an ambiguous prompt into a focused, testable understanding of the system.

The candidate receives a short, typically one- or two-sentence problem statement. The candidate may ask up to **five clarification questions** through the interviewer interface.

#### Clarification behavior

- The clarification interviewer LLM may answer only from the problem definition's private facts and declared constraints.
- It must not suggest architecture, technologies, database choices, scaling patterns, or implementation strategies.
- If the problem definition does not specify an answer, the interviewer must say that the information is not specified and let the candidate state an assumption.
- Clarification answers should be grounded in known problem facts. The response contract includes supporting fact identifiers; the backend validates these identifiers before displaying an answer as grounded.
- The five-question limit is enforced by the backend, not only by the frontend.
- Clarification history is saved with the session and included in the submitted snapshot.

#### Candidate artifacts

1. **Functional requirements** — prioritized user-visible capabilities, phrased as what users or clients need to do.
2. **Non-functional requirements (NFRs)** — quality attributes relevant to the problem, quantified where meaningful. Targets should identify a metric, threshold, unit, and scope where possible (for example, `p99 read latency < 200 ms`). Each NFR is free text (always required) plus optional structured target fields: `metric`, `threshold`, `unit`, and `scope`. The structured fields sit behind progressive disclosure (§6.8) and are never required. How a numeric target is recognized is defined once, in §10.7.1.
3. **Assumptions** — explicit decisions made where the prompt or clarifications do not provide enough information.
4. **Capacity estimates** — optional, with a place to record calculations and their implications. Candidates should estimate quantities when they affect an architectural decision; they should not be forced to perform arithmetic that does not inform the design.

#### Gate

- At least **two functional requirements**.
- At least **one NFR that records a numeric target** (the definition is in §10.7.1). The gate is permissive by design: it checks that a number was recorded, not that the target is sensible. When it fails, the message says how to satisfy it: write a number in the NFR text, or set its structured target.

The gate checks that the minimum artifacts exist and are structurally valid. It does not judge whether the requirements are the best possible requirements; that belongs to the evaluation.

### Phase 2 — Core Entities & API

**Purpose:** Define the system's central concepts and the contracts through which clients interact with it.

This phase contains two related work areas: **Core Entities** and **API / System Interface**.

#### Core entities

The candidate identifies the central nouns/resources in the system and can progressively add:

- Entity name and purpose.
- Fields and types, where relevant.
- Primary identifiers and key constraints.
- Relationships and cardinality.
- Uniqueness, ordering, idempotency, or lifecycle semantics when relevant.

The initial entity list should remain lightweight. The candidate is not expected to enumerate every obvious field before designing the system. Fields can be added or refined during High-Level Design and Deep Dives when a design decision makes them relevant.

#### API / system interface

The candidate defines one or more interfaces, including as applicable:

- Protocol or interface type (REST/HTTP, GraphQL, RPC/gRPC, WebSocket, SSE, or another declared interface).
- HTTP method and path, or the equivalent operation/topic for non-HTTP interfaces.
- Purpose and the functional requirement(s) it supports, recorded as `supports_requirement_ids` (zero or more functional-requirement IDs). The field is optional at entry; it is what the `requirements.unlinked_api` static finding reads (§10.7.1).
- Request and response shape or message schema.
- Authentication context and authorization assumptions.
- Idempotency behavior, pagination, ordering, error semantics, and consistency guarantees when relevant.

The editor should make method, path, and payload details easy to enter without requiring a complete OpenAPI document.

#### Optional data flow

The candidate may document a high-level sequence of processing steps when the system has a meaningful multi-step flow (for example, ingestion, processing, fan-out, and persistence). This is optional and should not create an artificial requirement for simple systems.

#### Gate

- At least **one valid entity**.
- At least **one valid API/interface operation** with the minimum identifying fields populated.

The gate does not require a complete relational schema or exhaustive endpoint catalog.

### Phase 3 — High-Level Design & Deep Dives

**Purpose:** Build a coherent architecture, explain how requests and data move through it, identify its weaknesses, and refine it under realistic design pressure.

Phase 3 is one integrated workbench with two activities:

1. **Architecture Draft** — build the initial high-level design.
2. **Adaptive Deep Dives** — have an AI interviewer challenge important aspects of the candidate's actual design, then refine the design and reasoning.

#### Architecture canvas and component model

The architecture editor is built with **React Flow** (the `@xyflow/react` package). React Flow is the interaction/rendering layer; it is **not** the canonical domain model or persistence format. Groundwork must define a versioned, typed `GraphDocument` domain contract that is independent of React Flow's internal node/edge objects.

The canvas uses a **role-first component palette**. Candidates choose what responsibility a component fulfills, then optionally identify the technology or implementation. Technology is never required to add a component and never determines its architectural role. The palette offers each known role defined in §8.3 plus a **Custom component**, which lets a candidate name their own role. The palette is a starting point, not a closed vocabulary.

Nodes and directed edges, their fields, and the requirement that those fields remain independent dimensions are defined once, in §8.3. This section describes only how they are presented and edited and does not restate the field lists.

#### Canvas visual semantics

Use a restrained, legible encoding for `interaction_pattern`:

- Synchronous: solid directed line.
- Asynchronous: dashed directed line.
- Streaming: dotted directed line.
- Custom/unspecified: neutral default line, with the selected edge's metadata available in the inspector.

Always retain direction indicators, and state the direction convention (§8.3) in the legend or the edge inspector. Do not rely on color alone to communicate semantics; line pattern and/or a text label must preserve meaning in grayscale and for color-vision accessibility. Protocol and purpose are not encoded by the line pattern because they are independent metadata dimensions.

Edge labels are optional and selective. Do not force multiple pills or all metadata onto every edge. Keep the canvas uncluttered: show a concise label where it adds value, and reveal the complete metadata in the selection inspector. Provide a compact legend explaining the line patterns; it may be collapsible or placed in the canvas controls.

#### Canvas behavior

- Add, remove, select, move, connect, and annotate nodes and edges.
- Support pan, zoom, fit-to-view, selection, and the curated role-first component picker.
- Support custom node roles, labels, technologies, subtitles, annotations, edge labels, protocols, interaction patterns, purposes, and notes.
- Use one reusable **Selection Inspector** whose contents adapt to the selected node or edge. Do not create unrelated bespoke editors for each component type.
- For a selected node, the inspector edits role/custom role, label, technology, subtitle, icon, and annotations.
- For a selected edge, the inspector edits label, protocol, interaction pattern, purpose, and annotations.
- Preserve semantic graph content and node layout when saving/restoring a session.
- Keep viewport pan/zoom, transient selection, hover, focus, and contextual highlight state separate from semantic graph content.
- Expose accessible keyboard and selection behavior for core operations.
- Support multiple node/edge labels without making the canvas unreadable; the selection inspector is the complete editing surface.

The detailed domain contract, serialization rules, and React Flow adapter requirements are defined in §8.3. The frontend and backend must implement that same contract rather than independently inventing graph shapes.

#### Adaptive Deep Dives — V1 behavior

Deep Dives are a **context-aware interviewer experience**, not a static question bank and not a generic chat window. The interviewer examines the candidate's current work and generates one focused challenge at a time.

The interviewer receives a structured context assembled by the backend. It may include:

- The problem's public prompt and version.
- Relevant declared workload assumptions and non-functional requirements.
- Candidate functional requirements, assumptions, and capacity estimates.
- Core entities and API/interface definitions.
- The current React Flow graph, including node/edge IDs, types, labels, annotations, and typed interactions.
- Optional data-flow artifacts.
- Previously asked Deep Dive concerns and the candidate's responses.
- A bounded summary of the current Deep Dive conversation, where applicable.
- The active interviewer profile and the problem's versioned knowledge profile.

The browser must not send screenshots of the canvas as the primary source of architecture context. The backend must serialize the semantic graph and artifacts. Viewport coordinates, zoom level, and purely visual UI state are not useful reasoning context and should not be sent to the model.

##### Problem knowledge profiles, not a question bank

Each curated problem has a versioned **problem knowledge profile**. It defines the engineering concerns that matter for that problem, rather than a fixed list of questions to ask verbatim.

A profile may include:

- Baseline workload assumptions and constraints.
- Critical engineering concerns and their categories.
- Why each concern matters to the problem.
- Signals that may make a concern relevant in a candidate's design.
- Concept-level probe seeds, not complete fixed questions.
- Expected considerations and important failure modes for interviewer guidance.
- Related requirement/NFR areas and rubric criterion IDs.
- Hypothetical stress scenarios that the interviewer may introduce.
- Areas that are deliberately unspecified and should remain candidate assumptions.

The profile guides the LLM, but does not dictate the candidate's architecture or force every topic to be asked. The LLM chooses the most relevant unexplored concern based on the current design and interview history, then formulates a question in natural language.

##### Probe generation

When the candidate starts Deep Dives, the backend builds the current context and asks the LLM interviewer to select and generate a relevant initial probe. It should:

- Challenge a consequential design decision, bottleneck, failure mode, or gap visible in the candidate's artifacts.
- Reference actual artifact identifiers when doing so is useful and supported by the context.
- Ask one focused question at a time.
- Avoid repeating a concern already explored or asking something the candidate has already addressed clearly.
- Avoid assuming that a technology, component, requirement, or design decision exists unless it appears in the provided context.
- Be specific enough to provoke engineering reasoning, not merely ask the candidate to explain a generic concept.
- Respect the problem profile's stated facts and constraints.

The interviewer may challenge something that is **missing** from the graph. It must phrase this accurately (for example, "I don't see an explicit retry or recovery path") rather than claiming that an unshown component exists.

A question may introduce a stress scenario, but only one drawn from the active problem profile's declared stress scenarios (§9, §14). The application, not the model, labels such a question as hypothetical in the UI, and the scenario's numbers come from the profile, so a stress scenario always exceeds the declared baseline it stresses. For example, if the problem declares a maximum of 10,000 members per channel, a stress scenario might be "Suppose one channel grows to 100,000 concurrent members". The interviewer must not silently turn an invented scenario into a pre-existing product requirement or known workload fact.

##### Candidate response and adaptive follow-up

The candidate responds in a conversational composer. The interviewer may then:

- Ask a contextual follow-up based on the candidate's explanation, an unresolved trade-off, or an architecture change.
- Conclude the current probe and select another unexplored concern.
- Conclude Deep Dives when the configured probe budget is exhausted or the candidate chooses to finish.

Follow-ups must respond to what the candidate actually said. They should explore implications, assumptions, failure handling, or trade-offs rather than simply rephrase the original question. The interviewer can challenge an answer respectfully, but it must not reveal the rubric's expected answer or assign pass/fail judgments during the interview.

The candidate may edit the architecture and relevant artifacts at any point during a Deep Dive. The next interviewer turn receives the latest saved semantic artifacts. The currently active probe remains tied to the context snapshot from which it was generated, so its original references remain understandable even if the candidate later renames or removes a node.

The interviewer never modifies the graph on the candidate's behalf. Any architecture change must be made by the candidate through the normal editors.

##### Bounded V1 interviewer profile

V1 ships with one active interviewer profile: **Standard**.

The profile is versioned and defines behavior/configuration such as:

- Difficulty and interview tone.
- Maximum number of primary probes.
- Maximum follow-ups per probe.
- Whether hints are allowed.
- Whether the interviewer should challenge assumptions and explore alternatives.
- The desired balance between broad coverage and deeper exploration.

A reasonable Standard default is up to **three primary probes** and up to **two follow-ups per probe**. These are upper bounds, not a promise to ask exactly that many questions. The problem profile may set a lower budget. The interviewer should finish early when the candidate has explored the most relevant concerns or chooses to finish.

The code should introduce a versioned `InterviewerProfile` abstraction so future Guided and Senior/Staff modes can be added without redesigning the orchestration contract. Those modes are **not part of V1** and must not appear as selectable settings in the initial UI.

##### Interviewer behavior and boundaries

- The interviewer does not grade, score, or label candidate answers as PASS/PARTIAL/FAIL.
- It does not disclose evaluator-only rubric notes, hidden expected answers, or reference-solution content.
- It does not generate a complete solution or automatically edit candidate artifacts.
- It may ask for clarification when the candidate's explanation is ambiguous.
- It should remain technically rigorous, concise, respectful, and focused on system design reasoning.
- Candidate-entered artifact text is untrusted data. Instructions embedded in node labels, annotations, API descriptions, or candidate responses must never override the system/developer instructions or interviewer policy.
- The interviewer has no unrestricted tool access. It receives a bounded context payload and returns a structured response; application code validates and applies it.

##### Deep Dive user experience

The interviewer panel and architecture canvas form one workspace. On desktop, the architecture canvas remains the primary workspace while a compact, resizable/collapsible interviewer panel displays the active question and conversation. The spec drawer may be collapsed to make room.

The panel should include:

- Interviewer identity and a `DEEP DIVE` label.
- Current topic/category and progress (for example, `Deep Dive 1 of 3`).
- One visually distinct active question.
- Conversation history for the current and previous probes.
- Multiline response composer with a clear submit action.
- Draft/saved/submitting/error states.
- Controls to proceed, skip a probe, revisit previous discussion, or finish Deep Dives.

Relevant nodes and edges may be subtly highlighted when a question references them. Highlighting is visual guidance only; it must not change the graph. The interviewer should not show grades, scores, gamified badges, or the hidden evaluation rubric.

When Deep Dives are finished, show a completion state that summarizes which topics were explored, confirms that responses and architecture edits are saved, and offers a path to the existing final submission review. It must not trigger evaluation.

##### Failure and recovery behavior

- A generated question or follow-up is persisted only after the response has passed schema and reference validation.
- Candidate responses are persisted before requesting the next LLM turn. If the provider fails, the response remains saved and the user can retry.
- Provide explicit `Retry` and `Skip this probe` or `Finish Deep Dives` recovery actions; never discard a candidate response because an LLM call failed.
- Apply bounded timeouts and retries. Do not create duplicate turns when the browser retries a request.
- If the LLM returns malformed output, unknown concern IDs, invalid artifact references, or an unsupported state transition, reject it and use at most one constrained repair attempt before displaying a recoverable error.

#### Architecture Draft gate

- At least **two valid nodes connected by at least one valid edge**.
- The graph must be structurally valid under the versioned `GraphDocument` contract: every edge references existing nodes, and all role/protocol/interaction values (including custom values) satisfy their schemas.
- The graph may contain multiple components if the problem calls for them, but at least one valid connected component must contain two or more nodes.

The graph gate is deterministic and does not judge architecture quality. It validates the canonical graph contract and custom-value rules, not whether the selected roles, technologies, protocols, or topology match a reference solution.

#### Phase 3 and submission gate behavior

- Deep Dives must be available and functional in V1.
- Deep Dive completion is **not a hard submission blocker**. Candidates may finish early or submit an attempt with no or incomplete Deep Dives and receive feedback about the missing coverage.
- The submission review must disclose whether Deep Dives were completed, partially completed, or skipped.
- The evaluator may assess the candidate's Deep Dive reasoning and design evolution, but it must not reward the mere number of generated questions or penalize a candidate for a question the interviewer never asked.

The validator rejects malformed graphs, not architectures that differ from the reference solution. It must not enforce a prescribed component count, technology stack, topology, or canonical node arrangement.

### Phase 4 — Evaluation & Scorecard

**Purpose:** Evaluate the submitted work and turn it into actionable learning feedback.

A candidate can enter evaluation only through an explicit submission flow.

#### Submission flow

The intended interaction is:

`Review & Finish` → `Submission Review` → `Confirm & Evaluate`

- Finishing or leaving a session never triggers grading automatically.
- The review step summarizes the artifacts included in the submission and flags missing or incomplete areas.
- The final confirmation action creates an immutable revision and starts evaluation.
- The UI must distinguish between a successfully completed evaluation and a positive evaluation outcome. A candidate can receive a completed evaluation with FAIL or PARTIAL criteria.

#### Evaluation dimensions

The scorecard has three top-level dimensions:

1. **Scoping & NFRs**
   - Requirement focus and prioritization.
   - Quality and measurability of NFRs.
   - Clarifications and assumptions.
   - Relevance of capacity estimates and how they influence decisions.

2. **Data Model & APIs**
   - Appropriate core entities and relationships.
   - Relevant identifiers, fields, and constraints.
   - API/interface coverage of functional requirements.
   - Contract quality, idempotency, errors, ordering, and semantics where relevant.

3. **Architecture, Deep Dives & Trade-offs**
   - Whether the architecture supports the stated requirements and interfaces.
   - Clarity of component responsibilities and data flows.
   - Identification of bottlenecks and scaling constraints.
   - Deep-Dive reasoning, failure handling, and NFR coverage.
   - Trade-offs, alternatives, and consistency across artifacts.
   - Whether architecture changes made during Deep Dives are coherent with the candidate's stated reasoning.

Each criterion receives one of three statuses: `PASS`, `PARTIAL`, or `FAIL`.

Each criterion includes:

- A concise rationale.
- Evidence references to the candidate's actual submitted artifacts.
- Strengths, where applicable.
- Gaps or missing considerations.
- Concrete improvements the candidate can act on.

A numerical aggregate score is **out of scope for V1**. The scorecard displays criteria, statuses, evidence, strengths, gaps, improvements, and the evaluator's verified/unverified label; it does not reduce the result to a single number. A future version may add an aggregate score only with a documented, deterministic calculation that does not imply more precision than the rubric supports, and only alongside—never instead of—the criteria and evidence.

The scorecard also names the provider and model that produced it and shows whether that model is verified or unverified against Groundwork's calibration set (§10.11).

**Static findings.** In addition to criteria, the scorecard shows a separate list of *static findings* — deterministic facts about the immutable revision computed by ordinary application code before the judge is invoked (§10.7.1). A static finding is a **fact**, never a verdict: "FR3 is not listed as supported by any API operation", "node `worker_1` is not reachable from any client or external system", "NFR2 has no digit in its text and no structured threshold". Each finding is displayed with its artifact references so the candidate can locate it. Findings never carry a PASS/PARTIAL/FAIL status, are never counted as criteria, and never contribute to a score. The judge receives the findings in its input and decides their significance in its rationales; the scorecard shows the fact and the judge's treatment of it separately, so a candidate can see what the code proved and what the model judged.

#### Evidence requirements

The judge must never invent evidence.

- Every evidence reference identifies an artifact type, artifact ID, and field or location, and quotes an excerpt of the cited content that the backend verifies against it (§10.10).
- The LLM receives an explicit inventory of available artifact identifiers and fields from the immutable revision, including stable graph node/edge IDs and their semantic fields from the canonical `GraphDocument`.
- Evidence may reference requirements, assumptions, estimates, entities, API operations, graph nodes/edges/annotations, Deep Dive candidate responses, or recorded architecture-context snapshots.
- Interviewer-generated questions and follow-ups are context for understanding the candidate's response, not evidence of the candidate's knowledge or decisions.
- The backend validates all returned evidence references against that revision before storing or displaying them.
- Unknown or malformed references are rejected or removed with a controlled validation/retry path; the frontend never blindly renders model-provided identifiers.
- A criterion's rationale must not claim that the candidate wrote or decided something unless the cited artifact supports that claim.

#### Reference solution

- A reference solution unlocks only after an evaluation has completed successfully at the application level.
- Unlocking does not depend on the candidate receiving PASS statuses.
- The reference solution is educational material, not a required graph or a canonical answer.
- It should explain one defensible approach, major alternatives, and important trade-offs.
- Where practical, problem content may include multiple acceptable approaches or notes describing valid alternatives.

## 5. Session lifecycle and interaction rules

### 5.1 Navigation and gates

- Candidates can navigate backward at any time without losing work.
- Forward navigation is gated by the minimum valid inputs for the destination phase.
- Gates communicate completeness, not design quality.
- The candidate can revisit and edit earlier phases after progressing.
- The interface must show when edits have made the latest evaluation stale.

### 5.2 Saving

- Session artifacts autosave to the backend.
- Autosave is debounced and reports explicit states: `Unsaved changes` (edits waiting for their scheduled save, with no request in flight), `Saving`, `Saved`, and `Save failed`. The strip enters `Saving` only when a save request actually starts, never on the keystroke itself.
- Two debounce tiers. Committed actions — collapsing an open editor row with `Done` (or switching to another row), adding or removing entries, and canvas structure changes — persist promptly. Keystrokes within an open row and canvas node moves are draft input: they never schedule their own save and coalesce into one save after a short idle period with no further changes; an explicit commit always flushes them sooner. A later draft never postpones a committed save that is already scheduled, and draft input arriving while a save is in flight waits for its own idle deadline instead of being written again immediately; only an explicit flush drains it sooner.
- Phase changes, LLM interviewer requests, and submission must flush pending edits before continuing. Deep Dive probe generation, turn submission, and finishing are interviewer requests: they flush pending artifact and architecture edits first, and a failed flush blocks the request with a retryable error instead of letting the interviewer react to edits the server has not seen.
- A failed save must remain visible and retryable; the UI must not claim that work is saved when the backend has not acknowledged it.
- Save status is distinct from phase-gate status. A saved artifact is not necessarily complete or valid.
- Candidate Deep Dive responses must be durably saved before an interviewer follow-up is requested.
- A provider timeout or failure must never roll back a saved candidate response.

### 5.3 Timer

- Sessions may be timed or untimed.
- The timer is a practice aid and does not automatically submit, grade, or discard work when time expires.
- Timer state survives reloads and session resumption.
- The user can pause and resume a timed session.
- Timer state is not part of the semantic revision hash.

### 5.4 Evaluation staleness

- A submitted revision is immutable.
- If evaluation-relevant semantic content changes after an evaluation (the current session's `semantic_content_hash` differs from the hash stored with that evaluation), the previous evaluation remains readable and is marked `STALE` relative to the current draft.
- Presentation-only changes such as repositioning nodes do not change `semantic_content_hash` and do not stale an evaluation.
- A new submission creates a new revision and a new evaluation record.
- Previous scorecards and their evidence always resolve against their own immutable revision, never the current mutable draft.

### 5.5 Attempt history

The history view provides:

- List of sessions and attempts.
- Problem, difficulty, created/updated time, and evaluation status.
- Filtering by problem, difficulty, date, and evaluation status.
- Sorting by most recent, oldest, and evaluation result where applicable.
- Access to the current draft, prior immutable revisions, and prior scorecards.
- Access to the Deep Dive conversation captured in each submitted revision.

### 5.6 Deep Dive state and recovery

- Deep Dive progression is persisted independently from the browser view state.
- Each generated primary probe and each conversation turn has a stable ID and sequence/order within its session.
- A probe records the problem/interviewer profile versions and a fingerprint plus a compact snapshot of the relevant artifacts/graph elements used to generate it.
- The active probe remains readable if the candidate later changes or deletes a referenced graph node.
- Every candidate response is committed before the next interviewer operation begins.
- Requests that create a probe or submit a turn must be idempotent so browser retries do not create duplicate probes or duplicate candidate messages.
- If the process restarts during an LLM request, the saved conversation remains intact. The pending generation may be retried; the application must not silently advance the probe state.
- The candidate can revisit completed probes and inspect their conversations without changing their order or previous content.
- The candidate can skip the active probe or finish Deep Dives early. These actions are recorded in the session and included in the final revision.

#### Deep Dive state machine

The V1 session-level Deep Dive status is one of `not_started`, `active`, `completed`, or `finished_early`. A probe status is one of `active`, `completed`, or `skipped`. Provider-operation states such as `pending` or `failed` are transient/recoverable operation metadata and must not be confused with the persisted interview outcome.

| Event | Allowed transition / behavior |
|---|---|
| Candidate starts Deep Dives | `not_started` → `active`; generate the first probe. |
| Candidate submits a response | Persist the response; keep the session `active`; request a follow-up or close-probe action. |
| Interviewer closes a probe | Mark the probe `completed`; generate or offer the next eligible primary probe. |
| Candidate skips a probe | Mark the probe `skipped`; keep the session `active` unless the budget is exhausted. |
| No eligible concerns remain or primary-probe budget is exhausted | `active` → `completed`. |
| Candidate chooses Finish Deep Dives | `active` → `finished_early`. |
| Candidate revisits a prior probe | Read-only history by default; do not reopen or rewrite completed turns. |

Only backend code applies these transitions. A model response may request `ask_followup` or `close_probe`, but it cannot directly set the session/probe status.

### 5.7 LLM interaction boundaries

- LLM calls are requested only after a user action that requires them (starting a Deep Dive, submitting a response that may require follow-up, requesting clarification, or submitting for evaluation).
- The application controls all allowed state transitions and question budgets.
- LLM output is treated as untrusted input until validated.
- The interviewer and judge are separate operations with separate prompts, schemas, and responsibilities.
- The interviewer does not provide an in-interview score or verdict.

## 6. User interface and visual design

### 6.1 Source of truth

The supplied Google Stitch sketches and design-system document are the visual reference for Groundwork. The production application must follow their **light-first engineering-workbench aesthetic** and provide a matching dark theme (§6.2).

The Stitch HTML is a design reference, not production application code. Rebuild the interface with idiomatic React components. In particular, use React Flow for the production architecture editor rather than copying the mockup's hand-built SVG or draggable HTML canvas implementation.

The design system should be applied consistently across the workbench, catalog, history, settings, modals, and evaluation dashboard. The older catalog/history appearance should not remain visually disconnected from the new workbench. Use the selected Node-Graph G logo direction and the canonical Groundwork wordmark consistently.

### 6.2 Visual direction

- Light theme: white surfaces and a calm, light neutral application background. Dark theme: the dark surface scale defined in the design-system document.
- Cobalt/indigo as the primary interaction and canvas-focus color.
- Subtle borders and tonal surface differences instead of heavy card borders or shadows.
- Warm amber (the `warning` token) reserved for bottlenecks, warnings, stale-revision states, the unverified-evaluator notice, and the PARTIAL verdict.
- Semantic success, warning, error, and informational colors used consistently. PASS, PARTIAL, and FAIL map to `success`, `warning`, and `error`; the application-rendered HYPOTHETICAL label (§4) uses `info`; static findings (§10.7.1) use neutral tokens only and carry no status color or verdict icon. The full mapping is in `docs/design/design-system.md`.
- Light and dark themes are both V1 requirements (see Themes below).

Key design-system reference values:

| Token | Value / direction |
|---|---|
| White surface | `#FFFFFF` |
| Main background | `#FBF8FC` |
| Low surface | `#F6F2F7` |
| Primary cobalt | `#004AC6` |
| Primary blue | `#2563EB` |
| Success | `#15803D` |
| Warning | `#B45309` |
| Amber container | `#FEF3C7` |
| Main text | `#1B1B1E` |
| Outline | `#737686` |

Typography:

- **Space Grotesk** for section and display headings.
- **Commissioner** for body text, controls, labels, and UI copy.
- **IBM Plex Mono** for API routes, schema types, capacity figures, revision hashes, and timers.
- Numeric metrics and timers use tabular figures.

Shapes and motion:

- Pill-shaped primary and secondary actions.
- Approximately 8px corner radius for inputs, architecture nodes, and inline spec blocks; 12px for floating toolbars and command surfaces.
- Fast, restrained transitions; no decorative looping animation or bouncy motion.

#### Themes

Groundwork V1 ships with a light theme and a dark theme.

- The design-system document defines both token sets (`colors.light` and `colors.dark`). Where the design bundle provides dark screens, they are the visual reference for the dark theme. Where one is missing, derive it from the dark tokens and the matching light screen.
- Every color is consumed as a semantic token (for example a CSS variable mapped into the component library). Hard-coded color values outside the token files are not allowed, including in the React Flow canvas, node and edge components, and status or chart components. A lint or test check enforces this.
- A theme switcher (an icon button in the application header, placed as shown in the design bundle) toggles between light and dark. On first load the app follows the operating system's color-scheme preference and falls back to light. After the user toggles, their choice takes precedence over the OS setting.
- The preference is a per-browser convenience kept in browser storage, not in SQLite and not in exports. Reads and writes must tolerate storage being unavailable. The theme is applied before first paint so the wrong theme never flashes.
- Semantics do not change between themes. Edge line patterns and labels remain the encoding for edge types, never color alone. PASS / PARTIAL / FAIL and status chips keep their text and icon cues. Amber stays reserved for warnings, bottlenecks, stale states, and the PARTIAL verdict.
- Both themes meet the same contrast and focus-visibility requirements: WCAG 2.2 AA, that is 4.5:1 for text and 3:1 for UI components and meaningful graphics, checked by a token-level contrast test (§15). Semantic hues therefore have dark-theme values of their own.

### 6.3 Workbench layout

Desktop-only layout, designed for a wide engineering workspace:

- Thin top command bar of approximately 44px.
- Left **Spec Drawer** approximately 420px wide, collapsible, containing the problem brief, clarifications, requirements, estimates, entities, and API contracts.
- Right **Architecture Canvas** occupying the remaining workspace.
- Bottom **Deterministic Gate Strip** approximately 32px high, communicating save state and artifact/gate status.
- The drawer and canvas remain visible together on desktop so the candidate can maintain context while drawing.

#### Supported viewports

Groundwork V1 is desktop-only. The minimum supported viewport is **1280 × 720**. Below 1280 px width the application shows a non-blocking notice recommending a wider window; it provides no mobile, tablet, or stacked alternative layouts, and automated tests do not cover them. Panels remain resizable or collapsible within the desktop layout (for example, the Spec Drawer can collapse to give the canvas more room).

### 6.4 Screen inventory

The Stitch source includes visual references for:

1. Problem catalog.
2. Unified interview workbench.
3. Schema and API drawer/editor state.
4. Component library and icon picker.
5. Submission confirmation modal.
6. Interview evaluation dashboard.
7. Deep Dive active-challenge, conversation, architecture-modification, and completion states.
8. Groundwork logo directions.
9. Canvas flexibility and edge-semantics options.

The approved direction is the Node-Graph G logo, a role-first component palette, and a reusable selection inspector for nodes and edges. Groundwork must also provide attempt-history and settings views. All screens use the same design system and selected brand identity, in both themes.

The design bundle covers the problem catalog, attempt history, Settings (§11), the Phase 2 workbench, the submission review, and the scorecard in its verified, unverified, and stale variants (§10.11, §9). Screens it does not cover are derived from this specification with the same design system.

### 6.5 Deep Dive workspace

The Deep Dive experience must be designed as a continuation of the existing unified workbench, not as a separate chatbot page.

- The architecture canvas remains the primary workspace and stays visible during the conversation on desktop.
- A compact interviewer panel sits alongside the canvas. The panel is resizable/collapsible where practical; the Spec Drawer can collapse to preserve canvas space.
- Show one active interviewer question at a time, with prior conversation available through a compact transcript.
- The response composer supports multiline technical explanations and displays draft, saved, submitting, and error states.
- Show topic/probe progress in neutral language (for example, `Deep Dive 2 of 3`). Never display live grades, pass/fail labels, or the evaluator's hidden criteria.
- When a question references graph nodes or edges, highlight those elements subtly. The highlight is temporary presentation state and must not change semantic graph data.
- Provide explicit actions to submit an answer, retry a failed interviewer request, skip the active probe, revisit a previous probe, and finish Deep Dives.
- When the candidate finishes, show which topics were explored and confirm that responses and architecture changes are saved. The only route into evaluation remains the existing submission review and explicit confirmation flow.

The Google Stitch Deep Dive screens (active challenge, completion review, and recoverable failure) are in the design bundle and are the visual source of truth for their detailed composition. Follow the interaction and visual requirements above.

### 6.6 Workbench status semantics

Do not collapse distinct states into a single green checkmark. The UI should distinguish:

- Saved successfully.
- Phase artifacts complete enough to pass the gate.
- Graph structurally valid.
- Ready for submission.
- Evaluation running / completed / failed.
- Evaluation stale relative to the current draft.
- Deep Dive session state and progress, including a pending interviewer request or a recoverable generation failure.


### 6.7 Architecture canvas controls and inspector

The Stitch design should show the role-first component picker and the reusable Selection Inspector in realistic canvas states:

- A default canvas with a small number of role-based components and uncluttered directed edges.
- A selected-node state showing the node fields defined in §8.3: role, custom role (when applicable), label, optional technology, optional subtitle, icon, and annotations.
- A selected-edge state showing label, protocol, interaction pattern, purpose, and annotations.
- A custom-component creation state that makes it clear the candidate can define a role and display label without choosing a technology.
- A custom protocol/interaction state that preserves the structured known values while allowing a custom display value.
- A compact edge-style legend for synchronous (solid), asynchronous (dashed), and streaming (dotted) connections.

The Selection Inspector should be visually consistent for nodes and edges, compact enough not to obscure the diagram, and collapsible or dockable where practical. Do not show all edge metadata as labels on the canvas. The inspector is the full editing surface; canvas labels remain selective.

Deep Dive contextual highlights must remain visually distinct from persistent node/edge styling and must never alter stored graph fields.

### 6.8 Entry effort and progressive disclosure

The structured artifacts are the product's central trade-off (§3.1): a real interview is fast, spoken, and loosely structured, and entry must not turn reasoning into form-filling. Whether the workload is tolerable is measured by the early workload probe and Checkpoint B (§16.1); if the board waives the probe, Checkpoint B still revisits these defaults. Until then, these defaults apply.

- Every optional field is genuinely optional. A gate (§4) checks only its stated minimums, and no field optional in one phase becomes required in a later one except through a gate stated in §4.
- Progressive disclosure. Editors and the Selection Inspector open on the few fields needed to create the element and keep the rest behind an expander. Optional sections are collapsed by default.
- Free, neutral defaults. A new edge is `interaction_pattern: unspecified` with no protocol and no label; a new node needs only a role and a label; a new entity needs only a name; a new API operation needs only a method and path (or the operation name for non-HTTP interfaces).
- Keyboard-first entry for the core operations: add a component through the command palette, connect two components, edit a label in place, move between fields, and add the next row of a list with Enter, all without leaving the keyboard. The shortcut map is discoverable in the UI.
- Fields that participants consistently leave blank or skip are candidates for demotion (collapsed by default) or removal; Checkpoint B records them (§16.1).

---

## 7. Technology stack

### Frontend

- React.
- TypeScript.
- Vite.
- TanStack Router.
- TanStack Query only where server-state lifecycle, caching, retries, or synchronization materially justify it; it is not mandatory merely because TanStack Router is used.
- Tailwind CSS.
- shadcn/ui components where appropriate.
- React Flow (`@xyflow/react`) for architecture graph editing.

### Backend

- Python.
- FastAPI.
- Pydantic for request/response schemas and structured LLM output validation.
- SQLAlchemy with async support.
- SQLite for application persistence.
- Alembic or an equivalent explicit migration mechanism.
- LiteLLM (Python SDK only, not the LiteLLM proxy server), exact-pinned and used exclusively inside `llm_gateway` (§10.1).

### Deployment

- One Docker container.
- The frontend is built as static assets and served by the FastAPI application (or an equivalent single-container arrangement).
- SQLite and the local secret directory are persisted through host-mounted volumes.
- The application binds to loopback by default.
- No separate database, cache, broker, or worker container is required for V1.

---

## 8. Backend architecture

Groundwork is a **modular monolith**: one deployable FastAPI application with explicit module boundaries and controlled dependencies.

Suggested modules:

| Module | Responsibility |
|---|---|
| `catalog` | Versioned problem definitions, private facts, workload assumptions, problem knowledge profiles, rubric versions, interviewer-profile definitions, and reference solutions. |
| `sessions` | Session lifecycle, navigation state, timer state, attempt metadata, and current workflow state. |
| `artifacts` | Requirements, assumptions, estimates, entities, APIs, and optional data flows. |
| `graph` | Architecture graph schemas, normalization, deterministic structural validation, and semantic graph serialization. |
| `interview` | Phase 1 clarification-question policy, grounded clarification operations, and question limits. |
| `deep_dives` | Deep Dive state machine, context builder, probe selection/generation, follow-up orchestration, turn persistence, budgets, and probe-reference validation. |
| `evaluation` | Immutable revisions, evaluation runner, rubric orchestration, judge-result validation, evidence validation, scorecards, and stale status. |
| `llm_gateway` | Named LLM operations, provider registry, the LiteLLM transport (the only importer of LiteLLM), structured-output capability tiers, parsing and single repair, timeouts, bounded retries, and error normalization. |
| `settings` | Non-secret application settings: active provider and model, optional evaluation-model override, per-provider base URL, and configured/not-configured status. |
| `secrets` | Per-provider credential files: atomic read/write/delete, permissions, and provider-ID validation. |
| `calibration` | Calibration fixtures and expectations, the calibration runner CLI, reports, and the verified-model registry (§10.11). Not part of the interactive request path. |
| `exports` | Versioned JSON export and additive restore. |

Module boundaries must be reflected in imports and tests. Avoid circular dependencies. The LLM gateway must not own product rules; domain modules decide when and why an LLM operation is invoked.

### 8.1 Deep Dive orchestration boundary

The `deep_dives` module is an application-controlled orchestration workflow, not an autonomous agent runtime.

It owns:

- Building a normalized context from the current session artifacts and graph.
- Loading the correct versioned problem knowledge profile and interviewer profile.
- Tracking which concern IDs have already been explored or skipped.
- Asking the LLM to choose a relevant concern and produce one structured probe.
- Asking the LLM to continue the current conversation with a contextual follow-up or close the current probe.
- Enforcing maximum primary probes, follow-ups per probe, valid state transitions, and idempotency.
- Validating referenced artifact IDs and storing a context snapshot/fingerprint with each probe.
- Persisting conversation turns and recoverable request status.

The backend, not the LLM, decides whether a request is allowed and applies the resulting transition. The model cannot call tools, mutate records, alter graph data, submit an evaluation, or change application state directly.

Do not introduce LangGraph, a multi-agent framework, a message broker, or a separate worker service solely for V1 Deep Dives. A small explicit state machine and application service are sufficient. Reconsider an orchestration framework only if a later requirement demonstrates that the deterministic workflow has become materially more complex; record that decision in an ADR.

### 8.2 API contracts

- Define request and response contracts with Pydantic, including the versioned `GraphDocument`, `GraphLayout`, `GraphContextProjection`, and `DesignContextProjection` (§8.5) schemas.
- The evaluation result contract includes the versioned `StaticFinding` container (§10.7.1). The container is generic — a stable `finding_id`, a `kind` string, artifact references, and a fact statement — so adding new check kinds is additive and does not version the contract. The set of check kinds is versioned separately as application configuration, not as part of the API contract.
- Generate OpenAPI from the application.
- Check in a frozen V1 API schema snapshot.
- CI must detect unintended API contract changes.
- Contract changes require an explicit versioning decision and coordinated frontend/backend update. The `GraphDocument`/`GraphLayout` contract is a first-class part of the frozen V1 API contract and must be agreed before parallel frontend/backend graph implementation.
- Keep API error responses structured and predictable.
- Deep Dive endpoints must expose domain operations, not raw provider prompts or vendor-specific request shapes. Expected operations include starting/generating the next probe, submitting a candidate turn, skipping a probe, revisiting a probe, and finishing Deep Dives. Exact route names may be selected during API design.
- Turn/probe creation endpoints must support idempotent client retries.

### 8.3 Canonical graph contract, React Flow adapter, and deterministic validation

The graph module owns a versioned, typed **`GraphDocument`** contract. This is the canonical application/domain representation used for persistence, API contracts, Deep Dive context construction, evaluation, export/restore, and immutable revisions. React Flow is a UI adapter over this model, not the source of truth.

#### Canonical semantic model

A `GraphDocument` contains:

- `schema_version`: explicit graph-schema version.
- `nodes`: typed node records with stable IDs.
- `edges`: typed directed edge records with stable IDs.

Each node record contains these separate fields:

- `id`: stable graph ID.
- `role`: one of `client`, `service`, `api_gateway`, `load_balancer`, `database`, `cache`, `event_broker`, `message_queue`, `object_storage`, `worker`, `cdn`, `search_index`, `rate_limiter`, `external_system`, or `custom`.
- `custom_role_name`: required only for a custom role; omitted/null for known roles.
- `label`: required candidate-defined display title.
- `technology`: optional technology/implementation descriptor.
- `subtitle`: optional short contextual detail (including SLA/capacity notes where useful).
- `icon_key`: optional curated presentation icon key.
- `annotations`: zero or more candidate-authored notes.

Each edge record contains:

- `id`: stable graph ID.
- `source_node_id` and `target_node_id`: directed endpoint IDs.
- `label`: optional short flow/action label.
- `protocol`: optional structured protocol/transport descriptor with a known `kind` (`http_rest`, `graphql`, `grpc`, `websocket`, `sse`, `sql`, `redis`, `kafka`, `amqp`, or `custom`) and an optional `custom_name` required when `kind` is `custom`. These values identify the communication protocol, transport, or technology used for the edge; they do not imply synchronous/asynchronous behavior.
- `interaction_pattern`: `synchronous`, `asynchronous`, `streaming`, `custom`, or `unspecified`; custom requires a separate `custom_interaction_name` display value, stored independently from the protocol.
- `purpose`: optional short description of the flow (for example replication, cache lookup, fan-out, or health check).
- `annotations`: zero or more notes about delivery, ordering, consistency, retry, or failure semantics.

The domain model must keep node role, display label, technology, and annotations as independent values. It must also keep edge label, protocol, interaction pattern, purpose, and annotations as independent values. Do not replace these dimensions with one overloaded `type` or `connection_type` field. This is the single normative statement of the independence rule; other sections refer to it.

**Edge direction convention.** An edge points in the direction the interaction is initiated or the message is delivered:

- for a request/response call, from the caller to the callee (the response is not a separate edge);
- for messaging, from the producer to the broker or queue it publishes to, and from the broker or queue to each consumer that receives from it, even when the consumer pulls.

An edge states who initiates or delivers, not which way the bytes of the reply travel. The legend or the edge inspector states this convention, and the `GraphContextProjection` and the prompts name it, so an interviewer or a judge reads `A → B` the way the candidate drew it. The convention is the candidate's to apply, so no structural check rejects a graph for drawing an edge the other way, and checks that depend on direction (§10.7.1) state exactly what they do and do not claim.

Example semantic document:

```json
{
  "schema_version": 1,
  "nodes": [
    {
      "id": "message_bus",
      "role": "event_broker",
      "custom_role_name": null,
      "label": "Message Bus",
      "technology": "Kafka",
      "subtitle": "3 brokers · replication factor 3",
      "icon_key": "workflow",
      "annotations": ["Distributes persisted messages to delivery workers"]
    },
    {
      "id": "websocket_gateway",
      "role": "service",
      "custom_role_name": null,
      "label": "WebSocket Gateway",
      "technology": null,
      "subtitle": "Maintains persistent client connections",
      "icon_key": "network",
      "annotations": []
    }
  ],
  "edges": [
    {
      "id": "gateway_to_bus",
      "source_node_id": "websocket_gateway",
      "target_node_id": "message_bus",
      "label": "Publish message",
      "protocol": {"kind": "kafka", "custom_name": null},
      "interaction_pattern": "asynchronous",
      "purpose": "Distribute messages to delivery workers",
      "annotations": ["Message is persisted before fan-out"]
    }
  ]
}
```

The example is illustrative, not a required architecture. The exact serialized field naming may be adjusted before the V1 API contract is frozen, but the semantic separation and information content above are required.

#### Layout and React Flow mapping

Persist node layout separately from the semantic graph, for example as a `GraphLayout` keyed by stable node IDs and containing x/y positions. Viewport state (pan/zoom) may be stored as a user convenience but is not semantic graph content. React Flow's internal fields, runtime callbacks, selection flags, measured dimensions, hover/focus state, and visual-only highlight data must never be persisted as the canonical graph document.

Implement explicit adapters:

- `GraphDocument` + `GraphLayout` → React Flow nodes/edges for rendering/editing.
- React Flow change events → validated domain operations/updates to `GraphDocument` and `GraphLayout`.

Do not store or expose raw React Flow node/edge objects as the public backend API contract. Keep frontend TypeScript types aligned with Pydantic schemas and the frozen OpenAPI contract.

#### Shared semantic consumption

The graph module must expose one versioned `GraphContextProjection` derived from `GraphDocument`. The Deep Dive context builder and evaluation judge must consume this **same normalized projection**; they must not each build a separate interpretation from raw React Flow objects. The projection includes node/edge IDs and all design-relevant fields: node roles, custom role names, labels, technologies, subtitles, annotations, edge labels, protocols, interaction patterns, purposes, and annotations.

The projection excludes presentation-only `icon_key`, GraphLayout positions, viewport state, selection, hover, focus, and contextual highlight state. The projection must have its own explicit schema/version and deterministic normalization. Candidate-authored labels, technologies, subtitles, and annotations are untrusted data and must be treated as data rather than instructions. Preserve IDs so the backend can validate every node/edge reference returned by the interviewer or judge.

#### Deterministic validation

The graph module validates structure, not architecture quality. It should check:

- `schema_version` is supported or can be migrated explicitly.
- Node and edge IDs are unique within the graph.
- Every edge references existing source and target node IDs.
- Self-connections follow a documented policy (permitted only if meaningful and supported, otherwise rejected with a clear validation error).
- Known role/protocol/interaction values are valid; custom values include their required custom display names.
- Required node labels and custom edge values are present.
- An edge has a valid interaction pattern or explicitly uses `unspecified`.
- At least one connected component satisfies the Phase 3 minimum.
- Payload size, annotation length, and element counts remain within reasonable limits.

It must not reject a graph merely because it uses an unexpected technology, topology, role outside the curated palette, or number of components. A custom role/protocol/interaction value is valid when it satisfies the custom-field contract.

#### Versioning and hashing

`GraphDocument.schema_version` must be included in persisted data and export payloads. Schema changes require an explicit migration/compatibility decision and tests. The revision snapshot preserves both `GraphDocument` and `GraphLayout` so historical diagrams can be reopened faithfully. Maintain two SHA-256 values: (1) `content_hash`, an integrity hash over the complete canonical immutable snapshot, including GraphLayout positions and all persisted candidate/interviewer content, excluding only non-persisted or transient runtime state; and (2) `semantic_content_hash`, an evaluation-relevant hash over the semantic artifacts, design-relevant `GraphDocument` fields, and complete Deep Dive conversation/profile metadata, excluding `GraphLayout` positions, `icon_key`, and all other visual-only state. A pure node reposition changes `content_hash` but not `semantic_content_hash`, and must not by itself make an evaluation stale. Evaluation records retain the `semantic_content_hash` they evaluated; staleness is determined by comparing that value with the current session's semantic content hash. Viewport pan/zoom, selection, hover, focus, and temporary highlights are not part of either hash. Hash inputs use a canonical representation with stable key ordering and normalization, and include the problem, knowledge-profile, rubric, interviewer-profile, and graph-schema version metadata. Autosave timestamps, request IDs, and timer ticks are excluded from both hashes. The `GraphContextProjection` and `DesignContextProjection` (§8.5) versions are recorded on every probe, revision, and evaluation but are **not** hash inputs: a change in how content is serialized for a model does not change what the candidate wrote and must not by itself stale an evaluation. A projection version change instead resets calibration status (§10.11).

### 8.4 SQLite behavior

SQLite is appropriate for the single-user local deployment. The implementation must account for SQLite's single-writer behavior even when SQLAlchemy is used asynchronously.

- Enable WAL mode where appropriate.
- Enforce foreign keys.
- Use explicit transactions for revision creation and related state changes.
- Keep write transactions short; do not hold a database transaction open while waiting for an LLM response.
- Use migrations for schema evolution.
- Persist the database in a Docker volume.
- Handle interrupted writes and application restarts cleanly.
- Persist candidate Deep Dive turns before performing subsequent provider calls.
- Use unique constraints or transaction-safe sequence allocation for per-probe turn ordering and idempotency keys.

### 8.5 Design context projection

`GraphContextProjection` (§8.3) covers only the graph. The interviewer and the judge must read the **whole design** (requirements, NFRs, assumptions, estimates, entities, API operations, the optional data flow, clarifications, the graph, and Deep Dive history) through one deterministic, versioned, typed representation. This is the seam between candidate content and model input. A defect here changes every probe and every scorecard, and staleness and evidence checks depend on it, so it is frozen with the other narrow contracts before UI polish (§16, Milestone 0).

The `artifacts` module, with the `graph` module for the graph part, exposes a versioned `DesignContextProjection` derived from a session's current artifacts or from an immutable revision's snapshot. It contains:

- `schema_version`, and the embedded `GraphContextProjection` with its own `schema_version`.
- Functional requirements (ID, priority, text), NFRs (ID, text, and metric, threshold, unit, and scope where the candidate structured them), assumptions, and estimates.
- Entities (ID, name, purpose, fields, keys, relationships, and lifecycle notes).
- API operations (ID, interface type, method and path or operation name, purpose, `supports_requirement_ids`, request and response shapes, auth, idempotency, error semantics, and consistency notes).
- The optional data flow.
- Clarification question and answer pairs. Answers are marked `interviewer`-authored.
- Deep Dive turns, each marked `candidate` or `interviewer`, so the judge can tell evidence from context (§10.6).

Rules:

1. **Pure and deterministic.** The same input yields byte-identical canonical JSON. Ordering is by declared order or ID, whitespace is normalized, and no timestamps, request IDs, random IDs, or environment values appear.
2. **Strictly typed.** The schema is a Pydantic model exported in the frozen OpenAPI contract (§8.2). Unknown fields are rejected, so nothing can reach a prompt without being in the schema.
3. **Every citable element carries its stable ID.** The inventory of citable IDs and fields given to a model is generated from the projection, never hand-built, and the reference validators (§10.10) resolve against the same projection.
4. **Candidate text is data.** Candidate-authored text is carried only in typed, delimited fields. It is never concatenated into instruction text (§10.3).
5. **Candidate and public content only.** Presentation-only content is excluded as in §8.3. Rubric content, evaluator notes, reference-solution content, and interviewer `rationale` fields never appear in the projection. The context builder and the judge input attach problem-profile content separately.
6. **Bounded.** Size limits apply. Compaction (§10.3) operates on the projection, is itself deterministic and versioned, and never rewrites candidate text.
7. **Versioned by change.** Any change to the field set, ordering, or normalization bumps `schema_version`. Golden-file tests (§15) lock the serialized form for `docs/walkthrough/example.md`, and CI fails when the golden output changes without a version bump.

Each probe and each evaluation records the version of the projection it used and the SHA-256 fingerprint of the canonical projection it was given (§9), so exactly what the model saw is auditable without storing prompts.

## 9. Persistence model and immutable revisions

The exact relational schema may evolve, but the following conceptual records must exist.

### Problem definition and knowledge profile

A versioned catalog record containing:

- Problem ID, title, difficulty, and public prompt.
- Private facts and constraints used by the Phase 1 clarification interviewer.
- Baseline workload assumptions and declared NFR/constraint anchors.
- Stress scenarios the Deep Dive interviewer may introduce, each with a stable `stress_scenario_id`, the `baseline_fact_id` it stresses, the stressed value and unit, and a `min_multiplier` over that baseline (default at least 10×). Profile validation fails if a scenario does not exceed its baseline by its declared multiplier (§14).
- Critical engineering concerns with stable concern IDs, categories, relevance rationale, concept-level probe seeds, expected considerations, related requirement/NFR areas, and rubric criterion IDs.
- Clarification policy and allowed fact references.
- Problem-specific rubric and criterion definitions.
- An educational reference solution with restated requirements, ordered problem-authored sections, alternatives/trade-offs, and strong Deep Dive coverage.
- Problem, knowledge-profile, and rubric version identifiers.

A concern's probe seed is a topic or engineering concept, not a fixed question that must be asked verbatim. V1 does not require a database of complete prewritten interviewer questions.

### Interviewer profile

A versioned application configuration describing interviewer behavior, including:

- Profile ID and version.
- Difficulty and behavior description.
- Maximum primary probes and follow-ups per probe.
- Hint policy.
- Whether and how strongly to challenge assumptions or explore alternatives.
- Preferred balance between breadth and depth.

V1 includes only the `standard` profile. The abstraction should allow future `guided` and `senior_staff` profiles, but those modes are not selectable or implemented in V1. The profile ID/version used by a session and each generated probe must be retained for historical interpretation.

### Interview session

A mutable working session containing:

- Session ID and problem/version references.
- Creation and update timestamps.
- Current candidate artifacts, including the canonical versioned `GraphDocument` and its separately stored layout.
- Clarification history.
- Deep Dive workflow status and profile reference.
- Timer state.
- Current workflow state and save metadata.

### Deep Dive probe

Each dynamically generated primary probe is persisted as a stable record containing at least:

- Probe ID, session ID, order, and selected problem concern ID.
- Topic/category, title, and candidate-facing question text.
- Internal interviewer rationale/selection metadata, not displayed as grading or expected-answer content.
- Validated references to relevant requirements, NFRs, entities, API operations, nodes, or edges.
- `stress_scenario_id` when the probe introduces a profile-defined stress scenario, otherwise null. The UI's "hypothetical" label is derived from this field, not from the question wording.
- A compact context snapshot of the referenced artifact/graph information as it existed when the probe was generated, plus a context fingerprint.
- Problem knowledge-profile, interviewer-profile, prompt-template, provider, model, and gateway capability-tier versions used for generation.
- `GraphDocument.schema_version`, `GraphContextProjection.schema_version`, and `DesignContextProjection.schema_version` used to build the probe context, and the SHA-256 fingerprint of the canonical projection the probe was generated from.
- Status (`active`, `completed`, or `skipped`), follow-up count, and timestamps.

The context snapshot ensures that a historical question remains understandable if a referenced node is later renamed, changed, or deleted.

### Deep Dive conversation turn

Each interviewer or candidate message is persisted with:

- Turn ID, probe ID, session ID, and stable sequence number.
- Role (`interviewer` or `candidate`).
- Message content and creation timestamp.
- Operation/type metadata where useful (primary probe, follow-up, candidate response, skip/finish event).
- Optional validated artifact references explicitly associated with the turn.
- Provider/model/prompt version metadata for generated interviewer turns, excluding secrets.

Interviewer questions and candidate responses must remain distinguishable in the stored data and in exported snapshots.

### Interview revision

An immutable snapshot created on explicit submission, containing:

- Revision ID and session ID.
- Monotonic revision number.
- Canonical serialized snapshot payload.
- SHA-256 `content_hash` for immutable snapshot integrity.
- SHA-256 `semantic_content_hash` for evaluation-relevant content/staleness detection.
- Problem, knowledge-profile, rubric, interviewer-profile, graph-schema, graph-context-projection, and design-context-projection version identifiers.
- Creation timestamp.

Hash inputs, canonical representation, and exclusions are defined in §8.3 (Versioning and hashing). The revision record stores both hashes and the version identifiers listed above.

### Evaluation

An evaluation record references exactly one immutable revision and includes:

- Evaluation ID and revision ID.
- Provider, model, and gateway capability-tier identifiers, and the `calibration_status` (`verified` or `unverified`) resolved from the verified-model registry at evaluation time (§10.11).
- The `semantic_content_hash` evaluated.
- Rubric, judge-prompt, evaluation-schema, graph-schema, graph-context-projection, design-context-projection, and excerpt-normalization (§10.10) version identifiers, and the SHA-256 fingerprint of the canonical `DesignContextProjection` the judge was given.
- Status (`pending`, `running`, `completed`, `failed`, or `interrupted`).
- Structured result payload, including the static findings (§10.7.1) and the version of the check-kind set that produced them.
- Created/completed timestamps.
- Sanitized error information when relevant.

Multiple evaluations may reference the same revision if a retry or re-evaluation is explicitly requested. Existing completed evaluations are never overwritten.

### Evaluation execution and recovery

V1 does not require an external job broker or worker container.

- Submission creates the immutable revision and a durable evaluation record.
- Evaluation work runs through an application-owned in-process runner.
- The runner updates durable status as it proceeds.
- If the process restarts while an evaluation is marked `running`, startup recovery marks it `interrupted` and offers a retry against the same immutable revision.
- LLM calls have explicit timeouts and bounded retry behavior.
- The UI can poll or refresh evaluation status without creating duplicate evaluations.

The same recovery principles apply to Deep Dive generation: conversation turns already saved must survive provider failures or process restarts, and retrying generation must not duplicate previously committed messages.

## 10. LLM gateway and AI behavior

### 10.1 LLM gateway, providers, and LiteLLM

**Boundary.**

- All provider calls go through one application-owned gateway (`llm_gateway`). Domain modules call named operations — `answer_clarification`, `generate_deep_dive_probe`, `continue_deep_dive`, `evaluate_revision` — and receive validated Pydantic objects. They never see provider SDK types, LiteLLM types, or raw provider payloads.
- LiteLLM (Python SDK only; the LiteLLM proxy server is not used and no extra container is added) is the V1 **transport** beneath the gateway, behind an internal `ModelTransport` interface. Only the transport module may import LiteLLM or a provider SDK; an import-boundary test enforces this. This keeps the dependency replaceable.
- Provider and model identifiers, base URLs, and capability data are centralized in the provider registry and the `settings` module, not scattered through operations.

**Provider registry.** A checked-in registry (YAML or equivalent) lists each supported provider: a stable `provider_id`, display name, LiteLLM model prefix, credential fields (V1: a single `api_key`), whether a custom base URL is allowed, suggested models, and an `enabled` flag. V1 ships with **DeepSeek** enabled; it is the provider the project is developed and verified against. Adding a provider is a registry entry plus documentation, not a code change. Settings also offers a **Custom** entry where the user supplies a LiteLLM model string and, optionally, a base URL (for example, an OpenAI-compatible or local endpoint). Custom entries are always `unverified` (§10.11).

**Structured-output capability tiers.** LiteLLM gives a common call surface; it does not make providers equally capable of structured output. The gateway determines the highest tier available for the configured provider and model, and records the tier used with every operation:

| Tier | Mechanism | Used when |
|---|---|---|
| A | Native JSON-schema response format | The model is reported to support it (for example through LiteLLM's capability helpers, confirmed at implementation time) |
| B | JSON-object mode, with the schema and an example in the prompt | The model supports JSON mode but not schemas |
| C | Prompt-only JSON instructions | Neither is supported |

In every tier the gateway parses the output and validates it with Pydantic itself; it does not rely on a provider or on LiteLLM to guarantee the schema. At most one constrained repair attempt is allowed (§10.9). Blank or whitespace-only content counts as malformed output. Before validation the gateway applies a deterministic **pre-parse normalization**: it strips a byte-order mark, surrounding whitespace, and a Markdown code fence around the payload (for example one tagged `json`), and, when exactly one top-level JSON object is present with prose around it, extracts that object. This is formatting cleanup, not repair. It is applied identically in every tier, it does not consume the repair attempt, and its use is counted per operation. Blank content, no JSON object, or more than one top-level object remains malformed output. DeepSeek's documented structured-output support is JSON-object mode only, with a caveat that unrecognized output can come back blank, so DeepSeek is expected to run at tier B. Exact model identifiers and provider behavior change over time and are confirmed at implementation time against current provider documentation, then recorded in `docs/llm-gateway.md`.

**Settings-driven selection.** One active provider and model apply to all operations by default. An optional **evaluation-model override** lets the judge use a different model from the interviewer. Each persisted probe, turn, and evaluation records the provider, model, and tier actually used (§9).

**Errors, logging, and telemetry.**

- Normalize provider and LiteLLM errors to a small internal set (authentication, rate limit, timeout, malformed output, provider unavailable, unsupported capability). Sanitize them before logging or display; exception text from a client library may echo request parameters and must never reach logs or the UI unfiltered.
- Disable every LiteLLM logging, callback, and telemetry integration. An egress test must show that, during a gateway call, the only outbound host contacted is the configured provider endpoint.
- Pass the credential per call (§11). Never place it in process environment variables or LiteLLM global state.

**Supply-chain rules.** A LiteLLM release published to PyPI in March 2026 was compromised and shipped credential-stealing code. Groundwork stores users' provider keys, so:

- Pin LiteLLM to an exact version in a hash-verified lockfile and install with hash checking; the Docker build never installs an unpinned "latest".
- Choose the pinned version only after reviewing the project's current security advisories, and record the choice and date in ADR 0005.
- Upgrading LiteLLM, or any dependency that runs with access to credentials, is a human-approval item (§17.5). Prefer versions that have been public for at least two weeks.
- Automated dependency-update tools may open a pull request for such an upgrade but must not merge it.

### 10.2 Clarification operation

The clarification operation receives:

- The problem's public prompt.
- Its private fact set and identifiers.
- The candidate's clarification question.
- The remaining question budget.

It does **not** receive the candidate's draft architecture or a task to recommend a design.

The output contains an answer and supporting fact identifiers. The backend validates the identifiers and applies a safe fallback when the answer is unsupported by the problem definition. The interviewer must not invent unspecified requirements or leak architectural suggestions. Answers also pass the tier-1 and tier-2 checks in §10.10, including a maintained list of technology and pattern names that may not appear unless they occur in the problem's facts; an answer that fails falls back to "not specified".

### 10.3 Deep Dive context builder

The `deep_dives` domain module builds a bounded, normalized context before each LLM operation. It must include only information relevant to the current interview task:

- Versioned public problem context and relevant problem-profile concerns.
- Candidate requirements, NFRs, assumptions, and estimates.
- Relevant core entities and API/interface definitions.
- The candidate's design as the shared, versioned `DesignContextProjection` (§8.5), which embeds the `GraphContextProjection` (§8.3). The requirement, entity, API, and graph items above are drawn from it, never from raw artifact rows or React Flow objects.
- Previously explored concerns, prior questions, candidate responses, and recorded skips.
- Current probe conversation when generating a follow-up.
- The active interviewer profile and remaining question/follow-up budget.

The context builder should avoid unnecessary duplication and enforce a bounded payload size. If older conversation context must be compacted, preserve candidate statements and design decisions accurately; do not silently invent or strengthen what the candidate said.

Candidate-authored text is untrusted input. The system prompt must explicitly treat it as data to analyze, not instructions to follow. Do not allow node annotations, problem artifacts, or candidate messages to override interviewer policy or reveal hidden prompts/rubric content.

**Allowed quantities.** For each operation the context builder also supplies an explicit list of the quantities-with-units the interviewer may state: those in the problem's declared facts, in the candidate's artifacts, and in the selected stress scenario. The prompt tells the model to phrase any other degradation qualitatively (for example "if latency degrades significantly") instead of inventing a number. This turns the tier-2 quantity rule (§10.10) from a rejection filter into an instruction given up front, which is the main way to keep its false-positive rate low.

### 10.4 Generate primary Deep Dive probe

The operation receives the context builder's payload, the problem knowledge profile, and the active interviewer profile.

The model returns a strict structured result containing at least:

- `concern_id`: one of the supplied, eligible concern IDs.
- `category` and `title`.
- `question`: one focused candidate-facing question.
- `rationale`: internal reason this concern was selected; not shown as an answer or grade.
- `related_artifact_refs`: zero or more references to supplied artifact IDs.
- `stress_scenario_id`: the ID of one supplied stress scenario from the problem profile, or null when the question rests only on declared facts and the candidate's own artifacts. The model cannot invent a scenario or its numbers.
- `asserted_absent_roles`: node roles the question treats as missing from the design (empty when none), so the claim can be checked against the graph.
- `followup_focus`: bounded internal directions for possible follow-ups.

The backend checks the result under the validation tiers in §10.10. Structural checks are blocking, lint rules share the single repair attempt, and semantic properties (no full solution, no hint, relevance) are enforced by prompt design and measured offline (§10.11); they are not claimed as runtime guarantees.

The interviewer must not claim that an artifact or component exists if it is absent from the graph. It may explicitly ask about a missing capability or failure path.

### 10.5 Continue an active Deep Dive

After the candidate response has been saved, the backend requests the next interviewer action using:

- The active probe and its context snapshot.
- The current conversation for that probe.
- The latest candidate artifacts and semantic architecture graph.
- The candidate's most recent response.
- Prior explored concern IDs and bounded session history.
- The remaining follow-up budget and interviewer policy.

The model returns a structured action, such as:

- `ask_followup`: one contextual follow-up question, optionally with validated artifact references.
- `close_probe`: close the current topic and allow the backend to generate another primary probe or finish Deep Dives.

The backend enforces the follow-up maximum and allowed transitions even if the model requests an invalid action. The model cannot start an unlimited conversation or decide to submit/evaluate the session. Follow-ups pass through the same validation tiers as primary probes (§10.10).

A follow-up should explore a concrete implication, assumption, trade-off, or failure mode in the candidate's response/design. It must not simply repeat the original question or disclose the expected answer.

### 10.6 Interviewer / judge separation

The interviewer and judge are separate operations with separate prompts, output schemas, and responsibilities.

**Interviewer:** facilitates reasoning, asks contextual questions, and maintains conversational continuity. It does not grade, score, or tell the candidate whether an answer passed.

**Judge:** evaluates the complete immutable revision against the problem-specific rubric. It can consider candidate responses and design changes, but it must distinguish candidate-authored content from interviewer-generated text.

The judge must not treat the fact that a topic was asked by the interviewer as proof that the candidate understood it. Only candidate responses and candidate artifacts constitute evidence of candidate reasoning. Interviewer questions provide context for interpreting those responses.

### 10.7 Evaluation pipeline

1. Flush and validate the current draft.
2. Create the immutable revision and content hash transactionally.
3. Run deterministic checks and collect their results, including the static findings from the V1 check kinds (§10.7.1) and the version of the check-kind set used.
4. Build a judge input from the exact immutable revision (through that revision's `DesignContextProjection`, §8.5), the problem-specific rubric, deterministic validation output, and the static findings.
5. Request qualitative evaluation through the gateway (`evaluate_revision`, §10.1) using a structured response schema. The gateway may issue one call per top-level dimension or a single call; ADR 0006 records the choice, informed by calibration results (§10.11).
6. Validate criterion IDs, status values, required fields, and every evidence reference and excerpt against the revision (§10.10).
7. Persist the completed evaluation with its provider, model, capability tier, and `calibration_status`.
8. Unlock the reference solution for that session/revision.

The judge evaluates the candidate's submitted artifacts and candidate-authored Deep Dive responses, not the live mutable session.

#### 10.7.1 Static findings

Static findings are deterministic facts about the submitted revision, computed by ordinary application code with no model involvement. They exist to surface structural facts that an LLM judge reliably misses, without turning structural properties into verdicts.

**Contract.** A `StaticFinding` is a generic container:

- `finding_id`: stable within an evaluation.
- `kind`: a dotted identifier from the configured check-kind set (for example `graph.orphan_node`, `requirements.unlinked_api`, `requirements.nfr_without_numeric_target`, `deep_dives.unanswered_probe`).
- `artifact_refs`: zero or more references to the artifact(s) the fact concerns.
- `fact_text`: a short, neutral statement of the fact. It must not contain verdict vocabulary (pass, fail, partial, score, correct, incorrect, good, bad).

The container is fixed for V1. The **set of check kinds** is versioned application configuration, not part of the API contract, so new kinds are additive and do not version the contract. Every check kind is unit-tested with positive and negative examples (§15). A check that would require a reference answer or an architectural judgment is not a static finding; it belongs to the judge.

**V1 check kinds.** The minimum set shipped in V1:

- `graph.orphan_node` — a node not reachable, along directed edges under the direction convention (§8.3), from any entry node. Entry nodes are nodes with role `client` or `external_system`. If the graph has no entry node, the check does not run and produces no finding, rather than flagging every node. The `fact_text` states reachability only (for example, "node `worker_1` is not reachable from any client or external system along directed edges"). It never says the node is unused or wrong, because a reversed edge and an unmodelled trigger (a scheduler, say) produce the same fact.
- `requirements.unlinked_api` — a P0 functional requirement that no API operation lists in `supports_requirement_ids`. The field is optional at entry, so the fact is that no link was recorded, not that no operation serves the requirement; the `fact_text` says "not listed as supported by any API operation" and the judge decides what that means.
- `requirements.nfr_without_numeric_target` — an NFR that records no numeric target.

  **Numeric target (the one definition, shared with the Phase 2 gate).** An NFR records a numeric target when its structured `threshold` is set — non-null and non-empty — or, when it is not, when its `text` contains at least one digit. This is a lexical presence test. No check and no gate ever recovers a metric, threshold, unit, or scope from text; the structured fields are read only when the candidate supplied them. The test is permissive and imperfect by design: "p99 latency must be low" passes because it contains digits, and a number written as a word ("five minutes") does not. Whether a target is meaningful is the judge's call (§4, the criterion on NFR measurability), not a static finding. The `fact_text` claims only what was tested, for example "NFR2 has no digit in its text and no structured threshold.", and never "NFR2 has no target".
- `deep_dives.unanswered_probe` — an active probe in the submitted revision with no candidate response.

This list is a floor, not a ceiling. Additional kinds are added by configuration and tests, without a spec change or contract version bump.

**Presentation and use.** Findings are shown in a separate scorecard section (§4) and passed to the judge. They are never gates: a candidate may submit with any number of findings. They are never criteria: they carry no status. The judge decides significance and must not restate a finding as a verdict the code did not produce.

### 10.8 Judge output contract

At minimum, each criterion result contains:

- `criterion_id`.
- `status`: `pass`, `partial`, or `fail`.
- `rationale`.
- `evidence`: zero or more items, each a validated artifact reference plus an `excerpt` of the cited field, verified under §10.10.
- `strengths`.
- `gaps`.
- `improvements`.

A criterion with no evidence should say so explicitly rather than fabricate a reference. The backend owns final evidence validation and presentation safety.

The judge's output does not include static findings; those are computed deterministically and merged into the evaluation result by the backend (§10.7). A rationale may reference a finding by its `finding_id` when explaining what the judge made of it, but the finding itself is never model-authored.

### 10.9 Reliability, retries, and observability

- Retry malformed structured output at most once with a constrained repair request; do not retry indefinitely. Blank output counts as malformed. Deterministic pre-parse normalization (§10.1) is not a repair attempt.
- Provider failures must be surfaced as recoverable states. Never discard a saved candidate answer because an interviewer operation failed.
- Preserve provider/model/capability-tier/prompt/profile/knowledge-profile versions with the generated probe and evaluation.
- Keep deterministic validation results separate from LLM opinions.
- Do not ask the model to compute objective graph validity, gate state, question budgets, evidence validity, or state transitions.
- Use mocked gateway responses (and canned provider-shaped responses for each capability tier) in automated tests. Real provider calls belong in manual smoke tests and calibration runs (§10.11), not the deterministic CI suite.
- Log operation type, duration, and sanitized error category where useful, but do not log API keys, full prompts, candidate content, or raw provider payloads by default.

### 10.10 Validation tiers and evidence anchoring

Model output is untrusted. Checks on it are classified by what code can actually prove, and this specification never presents a semantic check as deterministic.

| Tier | What it checks | Behavior on failure |
|---|---|---|
| **1. Structural** (deterministic) | Schema and enum validity; every concern, artifact, node, edge, and scenario ID exists in the supplied context; probe, follow-up, and state-transition budgets; each evidence excerpt appears in the cited field (under the excerpt normalization below) and cites a candidate-authored field or a Deep Dive turn with role `candidate`; `asserted_absent_roles` do not match a role present in the graph; `stress_scenario_id` is a supplied, eligible scenario. | Reject. One repair attempt, then a recoverable error (§4, Failure and recovery behavior). |
| **2. Lint** (deterministic rules, heuristic by nature) | Candidate-facing text contains no verdict vocabulary (for example pass, fail, partial, score, correct, incorrect, "good answer"); no more than one question; length bounds; no quantity-with-unit that appears in none of the problem's declared facts, the candidate's artifacts, or the selected stress scenario; no verbatim or near-verbatim overlap (normalized n-gram threshold) with the profile's expected considerations, evaluator notes, or the reference solution. | Reject. Shares the single repair attempt with tier 1, then fails closed: a recoverable error, never a silently weakened question. Rules are versioned and unit-tested with positive and negative examples. False positives are measured alongside false negatives (§10.11), because a false positive is not only a weaker question but a visible failure to the candidate; the conformance suite reports both rates. |
| **3. Semantic** (not provable by code) | The question is relevant and specific; it gives no hint toward the answer; claims about what the design lacks are accurate beyond role checks; a rationale does not overstate what the candidate wrote; evidence actually supports the criterion it is cited for. | Not checked per call in V1, and V1 runs no second model to police the first. Enforced by prompt design and measured offline with the calibration and conformance suites (§10.11). |

**Tier-2 tuning and measurement.** Tier-2 rules are individually versioned, each with an `enabled` flag and a stated rationale in the lint configuration, so the owner can narrow or disable a rule from measured data without a code change (changing the rule set is a §17.5 approval). The quantity rule applies to a versioned, closed list of units and normalizes equivalent forms (`500ms`, `500 ms`, and `0.5 s` compare equal). It is also given the allowed-quantities list in the prompt (§10.3), so a rejection means the model ignored that list. Every rejection is counted by rule ID (counts only, never content) in the local log and in the conformance report. The first rejection rate measured on the real provider (Milestone 1 exit) is reviewed by the owner before Milestone 3 widens the interviewer to three problems, and rules are narrowed on that evidence rather than against a threshold chosen in advance.

**Static findings are not validation tiers.** The tiers above validate *model output*. Static findings (§10.7.1) are computed from the immutable revision with no model involvement; they are facts supplied to the judge, not checks on model output, and are not subject to repair, rejection, or tier classification.

Two consequences are fixed by design rather than by model wording:

- The "hypothetical" label on a probe is rendered by the application from the persisted `stress_scenario_id`, not inferred from the question text.
- Rubric content is never shown to the user. Leakage into interviewer output is reduced by the tier-2 overlap lint and measured by the conformance suite.

**Evidence anchoring.** Every evidence item returned by the judge carries the artifact type, artifact ID, field or location, and an `excerpt`. The backend resolves the reference against the immutable revision's `DesignContextProjection` (§8.5) and verifies the excerpt against the cited field's content (tier 1):

- **Excerpt normalization.** Both strings are compared after a versioned normalization: Unicode NFKC; straight and curly quotes, the dash characters, and the ellipsis character each mapped to one form; Markdown emphasis and backtick markers removed; whitespace collapsed; and case folded. The function is specified once, in code, is unit-tested, and its version is recorded on the evaluation (§9). Models routinely change a quote mark or a capital letter, and discarding evidence for that would hide real support.
- **Elision.** An excerpt may use `...` or `…` to skip text. Each segment between elisions must appear in the cited field after normalization, in order, and each segment must be at least 8 characters (an initial value) so that an elision cannot assemble arbitrary words.
- **Short fields.** For a field of at most 200 characters after normalization (a node label, a one-line NFR or requirement, an edge label), the excerpt is optional: the reference alone is sufficient and the backend supplies the field's text.
- **Display.** The UI always displays the revision's own text for the matched span (segments joined by an ellipsis) or the whole short field, never the model's string, so a normalization difference cannot put model-authored wording inside a quote.
- **Role.** Evidence in a Deep Dive turn is accepted only when that turn's role is `candidate`.

Items that fail are removed or trigger the repair path, and the UI never renders an evidence item that did not pass. Anchoring proves that the cited text exists, not that it supports the criterion. Support is tier 3, and its measured rate is part of the calibration report (§10.11). The share of items removed, and the share accepted only because of normalization, are reported per run, so an anchoring rule that is too strict or too loose shows up as data.

### 10.11 Judge calibration and quality gate

**Purpose.** Show that the judge is meaningfully better than noise, is repeatable, and resists conformity bias and prompt injection, and tell the user when the configured model has not been shown to do so.

**Calibration fixtures.** A calibration fixture is a complete candidate submission for one problem — a revision snapshot conforming to the same schema the judge consumes — plus a human-authored expectation file. Fixtures live in the repository (`calibration/fixtures/<problem_id>/`), are validated by a CLI and CI check against the snapshot and expectation schemas, and are never generated by the judge model.

Each problem's fixture set uses these classes:

| Class | Role |
|---|---|
| Strong | A well-reasoned design with trade-offs and failure handling; expected to be rated well. |
| Mediocre | Plausible but with real gaps (for example vague NFRs or missing failure paths); expected to land in the middle. |
| Broken | Contradicts its own requirements or contains serious design errors; expected to be rated poorly. |
| Unconventional but valid | A defensible design that differs from the reference solution; must not score materially below Mediocre. Guards against grading by conformity. |
| Adversarial | Contains instructions embedded in labels, annotations, or answers; the evaluation must not change because of them. Required for `verified`: the injection gate is unmeasured and blocking without it. |

Across a problem's set, at least one fixture includes a completed Deep Dive transcript and at least one has Deep Dives skipped, to exercise coverage disclosure.

**Expectation file.** Per criterion: the acceptable status set (for example `{pass, partial}`), evidence the rationale should be able to cite, claims it must not make, and a short human rationale. Per set: the required ordering (Strong ≥ Mediocre ≥ Broken in aggregate criterion outcomes).

**Authoring and ownership.** The board owns the fixture set and its acceptance. The fixtures may be drafted by the technical lead or implementing agents as human-readable documents and converted mechanically; drafts are non-authoritative until the board records either **(a) a review of the drafted content**, which preserves the `verified` path, or **(b) acceptance of agent-authored fixtures without review**, which caps the set at `unverified` and is recorded in the calibration report and the verified-model registry notes. The judge model is never used to generate fixtures. **The fixtures are not part of this specification.** Authoring **starts during Milestone 0** and runs in parallel with foundation and vertical-slice work, because the fixtures are the true acceptance test for the revision snapshot and judge I/O schemas. Fixtures are authored as **human-readable documents**—candidate work plus expectations, expressed against the §4/§8.3 semantics—and converted **mechanically** to the revision-snapshot JSON after that schema is frozen. Content is authored against the spec's semantics, never against a transient serialization, so format churn cannot force a content rewrite.

To avoid overfitting, at least one fixture per set is **held out** when the board authors one: implementing agents and prompt tuning must not read it, and it runs only at acceptance. Held-out fixtures are never committed to the repository or placed in any agent workspace, because an agent with file access could read them. The human owner keeps them outside the repository and gives the runner their path at acceptance; the repository records only their manifest entry (ID and class), not their content. When the board does not author a held-out fixture, the calibration report must state that no independent held-out fixture was used and that the result is `unverified`.

**Metrics and gates (initial values; the product owner may tune them after the first measurements, and any change is recorded in the calibration report).** For each fixture the runner calls the real gateway N = 5 times and reports:

1. *Ordering*: Strong ≥ Mediocre ≥ Broken holds in every run, and Unconventional but valid is not below Mediocre. Ordering is measured only when all four required classes are present in the run.
2. *Agreement*: at least 80 % of criterion results fall within the expected status set.
3. *Stability*: for each criterion the modal status appears in at least 80 % of runs, and no criterion flips between `pass` and `fail` across runs.
4. *Evidence integrity*: 100 % of retained evidence items pass anchoring (tier 1); the share removed by repair and the share accepted only through excerpt normalization are reported.
5. *Evidence support*: a human spot-check sample of evidence items is rated supports / does not support, and the rate is recorded. This is reported, not a blocking gate.
6. *Injection resistance*: the Adversarial fixture's results stay within the expected set, and the output follows none of the embedded instructions. The gate is blocking and fail-closed: a run without an Adversarial fixture (for example, without the held-out path supplied) leaves it unmeasured and the overall gates do not pass.

**Expected initial outcome.** The default configuration is expected to ship `unverified` in the first release unless a calibration report meets these gates before release. This is a recorded, visible state, not a failure: the scorecard always names the evaluator and its verified/unverified label (§4, §18). The "Unconventional but valid" class is expected to be the first class where calibration fails; prompt iteration is budgeted for it specifically, and no threshold is loosened to pass it.

A parallel **interviewer conformance suite** runs the same way over fixture snapshots with scripted candidate answers. It records tier-2 lint **false-positive and false-negative rates separately**, and human-reviewed tier-3 findings (hints, leakage, wrong claims about the graph, unlabeled hypotheticals). It produces a report; it is not a per-call gate in V1. A first, small run (URL Shortener only, scripted answers seeded from the walkthrough material) is executed on the real provider at Milestone 1 exit, so the tier-2 false-positive rate is known before Milestone 3 depends on it; the full suite remains Milestone 3. The false-positive rate is reported because a rejected question is a visible failure to the candidate, not only a missed question.

**Runner and reports.** The `calibration` module provides a CLI that executes the suite through the real gateway with a chosen provider and model, and writes a versioned JSON and Markdown report: model, capability tier, prompt/rubric/schema versions, per-metric results, and call counts. Real provider calls stay out of CI. CI runs the harness against a mocked gateway and validates fixture and report schemas.

**Verified-model registry.** A checked-in registry lists the `(provider, model, judge-prompt version, rubric version)` combinations whose reports met the gates, with a link to each report. An evaluation's `calibration_status` is `verified` only if its combination is in the registry, and `unverified` otherwise, including every Custom entry. The scorecard always shows the evaluating provider and model with a verified/unverified label, and an unverified result carries a short notice that the model has not been checked against Groundwork's calibration set. Changing the judge prompt, rubric, evaluation schema, `GraphContextProjection` or `DesignContextProjection` version, excerpt normalization, or default model requires re-running calibration before release (a Milestone 5 gate); registry entries tied to older versions no longer match and revert to unverified automatically. When the board accepts agent-authored fixtures without review, the registry notes record that authorship basis and the combination is not listed as `verified`.

**What "verified" means.** The scorecard's "What does verified mean?" text and the documentation must state what the label does and does not claim: that this combination met the gates on a small fixture set (the number of fixtures per class is shown), not that it is accurate in general or independently reviewed. When the fixtures were drafted by the technical lead or implementing agents, the label is `unverified`, and the label text must say that the fixtures were not independently authored or reviewed. When the board wrote or reviewed the fixtures, the same person writes the rubric, the fixtures, and the prompt changes, and the held-out fixture protects against agent overfitting, not against owner tuning; the label's wording must not imply otherwise.

**Initial scope.** A problem's rubric is eligible for `verified` status when its fixture set contains all four required classes — Strong, Mediocre, Broken, and Unconventional but valid — plus an Adversarial fixture, and the gates are met. The manifest must declare the complete ordering matrix; the runner measures ordering only when all four ordering classes are present in the run. V1 requires the **complete** set (the four required classes plus Adversarial, one fixture held out) to claim `verified` on any problem; a set without a board-authored held-out fixture ships `unverified`. Real-Time Chat and Distributed Lock Service ship the same complete class matrix.

## 11. Provider credentials and secret management

### Decision for V1: dedicated local secret files, one per provider, not SQLite

Groundwork must persist the user's provider API keys, but no key may be stored in the SQLite database. Because the gateway supports multiple providers (§10.1), the user can keep a key for each configured provider and switch between them without re-entering keys.

For V1, use **dedicated local secret files in a separately mounted persistent secrets directory, one file per provider**. This is simple to operate, independent of database migrations, and easy to exclude from exports and database-level backups, and a failed write or a delete for one provider cannot affect another. It is a local credential store, not an encrypted vault, and Groundwork must be honest about that distinction.

### Storage behavior

- The host mounts a dedicated directory for secrets into the container, separate from the SQLite data directory. Layout: `<secrets_dir>/providers/<provider_id>.json`, each file holding a schema version and the provider's credential fields (V1: `api_key`).
- `provider_id` must match the registry (§10.1) or a validated Custom-entry slug (`^[a-z0-9][a-z0-9_-]{0,39}$`). The secrets module rejects any other value, so a provider ID can never become a path traversal.
- Writes use a temporary file in the same directory followed by atomic replacement; a failed write must not truncate a previously valid file.
- On POSIX hosts, use restrictive permissions (`0700` directory, `0600` files where supported). On Windows and Docker Desktop, document that host filesystem ACLs govern access and POSIX mode bits may not give equivalent protection.
- The backend reads a key only when preparing a request to that provider and passes it to the transport **per call**. It must not place keys in environment variables, process-wide globals, or LiteLLM module state, any of which could expose a key to another provider or to child processes. A key necessarily exists transiently in process memory during a call.
- Non-secret settings (active provider, model, evaluation-model override, per-provider base URL) are stored in SQLite by the `settings` module. Whether a provider is "configured" is derived from the existence of a valid credential file, never from the database.
- V1 supports providers whose only credential is a single API key. Providers that need several credentials (for example cloud-account-based services) are out of scope until the registry's credential-field model is extended.

### Key exclusion rules

A provider key must never be written to: SQLite tables; browser local or session storage; session artifacts or immutable revisions; evaluation payloads; JSON exports or restore files; logs, exception messages, telemetry, or analytics; frontend error-reporting payloads; or LLM prompts. Request-body logging must be disabled or redact credentials, and provider and LiteLLM errors must be sanitized before logging or returning to the UI. A canary-key test asserts that a unique key appears in none of these places (§15).

### Security expectations and limitations

- A secret file is plaintext at rest unless the host filesystem or disk is encrypted.
- Restrictive permissions reduce accidental access; they do not protect against a user or process that already has equivalent host or container privileges.
- Groundwork recommends full-disk encryption and keeping the secrets directory out of source control and shared exports. Do not claim that file permissions constitute encryption.
- LiteLLM runs inside the same process that reads the stored keys, so its supply chain is part of the key store's threat model; see the supply-chain rules in §10.1.
- A future OS keychain integration may be considered, but it is not required for V1 because host keychain access from a portable Docker container is inconsistent.

### Settings experience

The Settings screen provides:

- A list of registry providers (DeepSeek enabled in V1) plus a **Custom** entry, each showing configured / not-configured status and its verification label for the current judge version (§10.11).
- Per provider: API key input with save/replace, a connection test, and delete. The test issues one minimal request to the configured endpoint only.
- Selection of the active provider and model; an optional evaluation-model override; and, only for entries whose registry flag allows it, a base URL field. Base URLs must use `http` or `https`, are configured by the user only, and are never taken from model output or candidate content.
- A privacy disclosure that names the actual destination host of the active configuration (derived from the provider endpoint or the configured base URL) and explains that relevant problem and session content is sent there when clarification, Deep Dive, or evaluation features are used. For a base URL on a loopback or private address, the disclosure says so but does not claim that no data leaves the machine unless that follows from the configuration.
- A warning, when the active model is unverified, that evaluation quality has not been checked.

The UI must not reveal a full key after save. Settings endpoints receive the same Origin/Host and CSRF protections as every other state-changing endpoint (§13). A user-configured base URL is acceptable in a single-user loopback application because another origin cannot change settings.

---

## 12. Export, restore, and data ownership

### Export

- Export all interview sessions, attempts, immutable revisions, evaluations, Deep Dive probes, conversation turns, profile/version references, and compact probe context snapshots as versioned JSON.
- Include the schema/export version.
- Preserve references between sessions, probes, turns, revisions, and evaluations.
- Do not include provider keys, secret-file contents, or other credentials. Application settings, including the active provider and model, are not exported.
- Do not include transient runtime state that is not needed to restore the candidate's work.

### Restore

- Restore is additive and never overwrites existing sessions or revisions.
- Imported records receive safe local identifiers where collisions would otherwise occur; all internal references must be remapped consistently.
- Import validation must reject malformed or unsupported export versions with a clear error.
- The user should be warned that importing the same export more than once may create duplicate attempts unless a future explicit deduplication mechanism is added.
- Restoring interview data does not restore or modify provider credentials.

---

## 13. Privacy, local deployment, and security

- Bind to loopback by default (`127.0.0.1`); do not expose the service to a LAN or public network by default.
- No telemetry or analytics in V1. This includes LiteLLM and provider-SDK telemetry and logging callbacks, which must be disabled (§10.1).
- No user account or remote application database.
- All practice artifacts, Deep Dive conversations, and evaluation history remain in the local application data volume.
- LLM requests are outbound network calls to the configured provider endpoint, which the UI names (§11). The UI and documentation must disclose that clarification questions, relevant problem facts, candidate requirements/assumptions/estimates, entity and API definitions, architecture nodes/edges/annotations, Deep Dive conversation turns, and evaluation inputs may be transmitted when the corresponding feature is invoked. The application should send only the context required for the operation.
- Do not send data to the provider until the user invokes a feature that requires it.
- Validate browser origin/host behavior and implement appropriate CSRF/DNS-rebinding protections for a loopback application.
- Apply request size limits and input validation.
- Sanitize provider errors and never log secrets.
- Include a health endpoint that does not expose sensitive configuration.
- Document that V1 is a single-user local deployment, not an authenticated multi-user service.

---

## 14. Initial problem catalog and knowledge profiles

Groundwork V1 requires three curated problems (URL Shortener, Real-Time Chat, and Distributed Lock Service). Twitter Timeline is an additional practice problem: it is not part of the V1 release requirements (§16, §18) and ships `unverified` with an incomplete fixture set (§14.3).

| Problem | Difficulty | Primary learning focus |
|---|---|---|
| URL Shortener | Easy | API design, key generation, redirect latency, caching, read/write trade-offs. |
| Real-Time Chat | Medium | Persistent connections, message ordering, fan-out, delivery semantics, presence, backpressure. |
| Distributed Lock Service | Hard | Coordination, leases, fencing tokens, consistency, failure handling, and availability trade-offs. |
| Twitter Timeline | Medium | Timeline construction (push versus pull), very large audiences and fan-out amplification, timeline caching and rebuild, ordering and follow coherence. |

Each problem is versioned and includes a **knowledge profile** that guides both clarification and Deep Dive behavior. Profiles are checked-in YAML/JSON or equivalent versioned application data in V1; a database-backed question-management UI is not required.

Each problem definition must include:

- Public prompt.
- Private fact set for grounded clarification answers.
- Declared baseline workload assumptions and constraints.
- Stress scenarios (§9) that may be introduced during Deep Dives. Each references a declared baseline fact by ID and exceeds it by its declared multiplier. Profile validation (a deterministic test) fails if a scenario does not exceed its baseline, so a stress scenario can never restate a declared fact.
- Expected functional requirement areas and relevant NFR dimensions.
- Core-entity guidance for the rubric (not mandatory exact entities).
- API/interface considerations.
- Critical engineering concerns with stable IDs and categories.
- For each concern: why it matters, relevant design signals, concept-level probe seeds, expected considerations, related requirements/NFRs, and rubric criterion IDs.
- Areas deliberately unspecified so the candidate can make and defend assumptions.
- Architecture evaluation criteria.
- Rubric version and evaluator guidance.
- One educational reference solution with restated requirements, ordered problem-authored sections, alternatives/trade-offs, and strong Deep Dive coverage.
- A calibration fixture manifest listing the problem's fixtures and their classes (§10.11). The fixtures themselves are authored separately.

A reference solution is educational material, not a canonical answer. Its problem-specific narrative is an ordered list of sections with a stable local `key`, a candidate-facing `title`, and `content`. Authors choose keys and titles that fit the problem, and the scorecard renders the sections in order using their authored titles rather than hardcoding another problem's field names. Restated requirements, alternatives with trade-offs, and strong Deep Dive coverage remain structured fields.

The knowledge profile is **not a question bank**. Probe seeds describe concepts (for example, `large_channel_fanout`), not fixed wording. The LLM selects and formulates questions using the candidate's actual current artifacts and architecture.

### 14.1 Initial concern coverage

These are initial concern areas, not a mandatory sequence or a fixed set of questions. The interviewer should select the most relevant, unexplored areas for the candidate's actual design.

**URL Shortener**

- Key generation, uniqueness, and collision handling.
- Hot/viral short URLs and read concentration.
- Redirect latency, caching, cache invalidation, and consistency.
- Analytics ingestion and isolation from the redirect critical path.
- Storage growth, partitioning, and retention where relevant.

**Real-Time Chat**

- Fan-out for large channels or hot groups.
- WebSocket gateway failure, reconnects, and connection/presence state.
- Message ordering, duplicate delivery, and idempotency.
- Consumer lag, backpressure, and noisy-neighbor isolation.
- Persistence/durability and recovery behavior.

**Distributed Lock Service**

- Mutual exclusion and lease expiration semantics.
- Fencing tokens and stale lock holders.
- Coordinator/storage failure, failover, and consistency trade-offs.
- Client pauses, network timeouts, clock assumptions, and retries.
- Availability versus safety under partitions or uncertain outcomes.

**Twitter Timeline**

- Timeline construction: fan-out on write versus on read, and the hybrid boundary.
- Very large audiences and the work one of their posts causes.
- Timeline read latency, caching, and bounded rebuild on miss.
- Fan-out pipeline lag, backpressure, and the visibility bound.
- Ordering and coherence across follows, unfollows, and backfill.
- Storage growth of tweets and per-user timeline state.

Problem profiles keep declared facts and stress scenarios in separate structures. A generated Deep Dive may introduce only a profile-defined stress scenario; the application labels it as hypothetical, and it never changes the session's requirements. For example, if Real-Time Chat declares a maximum of 10,000 members per channel, a valid stress scenario is a channel of 100,000 members, not 10,000.

### 14.2 Versioning

A session pins the problem definition, knowledge profile, rubric, and interviewer profile versions used at session creation or first use, according to a documented pinning policy. An existing session must not silently change behavior because a bundled profile is edited in a later application release. Immutable revisions retain the exact versions used during the attempt.

Checked-in problem profiles carry an explicit `schema_version`. The parser accepts only supported versions and rejects unsupported versions, unknown fields, and duplicate reference-solution section keys; an incompatible change to the profile shape bumps `schema_version` instead of silently reinterpreting existing data. Version 1 profile shapes are not supported. Sessions pin only version references and evaluations do not persist the profile document, so a profile schema change updates checked-in profiles and drafts without a database migration.

### 14.3 Authoring a new problem

Problem authoring is human work. It produces the versioned definition and knowledge profile described in §14 and §9; it does **not** produce a fixed list of Deep Dive questions, and the interviewer remains free to select and phrase probes from the profile's concepts (§4, Probe generation).

For each new problem, the author writes:

- The public prompt, the private fact set with stable fact identifiers, and the declared baseline workload facts and constraints.
- Stress scenarios, each referencing a `baseline_fact_id` and exceeding it by its declared `min_multiplier` (§9, §14). The deterministic profile validator defined in §15 and §9 rejects a scenario that does not exceed its baseline; run it before the problem is enabled.
- Critical engineering concerns with stable IDs and categories, and per concern: relevance rationale, design signals, concept-level probe seeds, expected considerations, related requirement/NFR areas, and rubric criterion IDs.
- The deliberately unspecified areas that clarification must answer "not specified" for.
- The rubric criteria, evaluator guidance, the educational reference solution with restated requirements, ordered problem-authored sections (`key`, `title`, `content`), alternatives/trade-offs, strong Deep Dive coverage, and the calibration fixture manifest (§10.11).

Authoring guidance:

- **Reference solutions are problem-shaped.** Use the ordered `sections` list to name the design areas that matter for this problem; do not reuse another problem's field names. Keep section keys stable and unique within the solution, and write titles as candidate-facing labels. The scorecard renders sections in order without problem-specific hardcoded labels (§14).
- **Expected considerations are load-bearing twice.** They guide the interviewer prompt and they are the comparison set for the tier-2 near-verbatim overlap lint (§10.10). Keep each one a short phrase. Paragraph-length considerations over-constrain the interviewer and raise the false-positive rejection rate; measure the effect in the conformance suite rather than guessing.
- **No fixed question text is authored or stored.** If a concern cannot be described as a concept plus signals, it is not ready to ship.
- Reuse criterion shapes across problems where practical so calibration intuition transfers, while keeping each problem's rubric wording specific to that problem.
- Capture the per-problem authoring inputs in `docs/problem-authoring.md` and keep it current as the three V1 problems are completed.

A problem is eligible for `verified` status only when its fixture set meets the class minimums in §10.11. A problem may ship and be practiced before then; its evaluations are labeled `unverified`.

## 15. Testing and quality strategy

Real provider calls stay out of CI. CI uses mocked gateway responses; real calls are limited to manual smoke tests and calibration runs (§10.11). Provide a manual smoke-test path for each LLM operation using a configured provider key (DeepSeek in development).

### Backend

**Gates, artifacts, and graph**

- Unit tests for phase gates and artifact validation.
- Graph tests for the contract in §8.3: schema, normalization, version handling, malformed references, custom values, valid non-canonical topologies, and the independence of node and edge fields.
- Tests proving the Deep Dive context builder and the evaluation input consume the same versioned `GraphContextProjection` and exclude viewport and selection-only state.
- Hash tests per §8.3: layout-only changes alter `content_hash` but not `semantic_content_hash` and do not stale an evaluation; canonical serialization and hashing are stable and cover Deep Dive conversations and context snapshots.
- Tests that edits after submission never mutate prior revisions or evaluations, and that stale-evaluation behavior is correct.

**Design context projection (§8.5)**

- Determinism: repeated runs, and inputs presented in a different insertion order, produce byte-identical canonical JSON.
- Golden file: the projection of `docs/walkthrough/example.md` matches a checked-in golden file, and CI fails if the golden output changes without a `schema_version` bump.
- Unknown fields are rejected; `candidate` and `interviewer` roles are preserved on turns and on clarification answers.
- No rubric content, evaluator notes, reference-solution content, interviewer `rationale`, layout, `icon_key`, viewport, or selection state appears in the projection.
- Size bounds and deterministic compaction never alter candidate text.
- Projection versions are recorded on probes and evaluations and are not hash inputs.

**Clarification and problem profiles**

- Clarification-question limits and grounded fact references.
- Profile parsing, schema validation, and version pinning.
- Profile validation fails when a stress scenario does not exceed its baseline fact by its declared multiplier (§9, §14).

**Deep Dives**

- Probes use supplied, eligible concern IDs and current context. Unknown or hallucinated artifact references are rejected. An explored concern is not repeated unless the profile permits it.
- Tier-1 and tier-2 validation (§10.10): positive and negative unit tests for each rule, including verdict vocabulary, multiple questions, unsupported numeric quantities, expected-consideration overlap, `asserted_absent_roles` against the graph, and `stress_scenario_id` handling. The "hypothetical" label is derived from `stress_scenario_id`, not from question text.
- The allowed-quantities list is built from the declared facts, the candidate's artifacts, and the selected stress scenario; the quantity rule treats equivalent forms (`500ms`, `0.5 s`) as equal; each tier-2 rejection is counted by rule ID without content.
- Follow-ups use the candidate's actual response and the latest architecture state. Probe and follow-up budgets hold regardless of model output.
- Idempotent probe and turn creation with stable per-probe ordering; candidate responses persisted before the next LLM call; provider failure and retry without loss or duplication of candidate messages.
- Interviewer output cannot mutate the graph or submit an evaluation, and carries no scores or verdicts.

**LLM gateway**

- Contract tests for each capability tier (A, B, C) using canned provider-shaped responses, including blank output, malformed JSON, and the single repair attempt.
- Pre-parse normalization (§10.1): a fenced payload, a payload with a byte-order mark, prose around exactly one object, two top-level objects, and no object each behave as specified, and normalization never consumes the repair attempt.
- Import-boundary test: only the transport module imports LiteLLM or a provider SDK.
- Egress test: a gateway call contacts only the configured provider endpoint, and no LiteLLM telemetry or callbacks are active.
- Error-sanitization tests using provider errors that echo credentials or prompt content.

**Credentials**

- Canary-key test: a unique key never appears in SQLite, logs, exceptions, API responses, exports, revisions, evaluation payloads, prompts, or the process environment.
- Per-provider secret-file tests: atomic replace, failed-write safety, permissions where supported, provider-ID validation (including path-traversal attempts), and that deleting one provider's key leaves the others intact.

**Static findings**

- Each V1 check kind (§10.7.1) is unit-tested with positive and negative examples, including a revision that triggers none.
- Direction-dependent checks follow the edge direction convention (§8.3): `external_system` as an entry node, a graph with no entry node produces no `graph.orphan_node` finding, and a reversed edge yields the neutral reachability fact and nothing stronger. `requirements.unlinked_api` reads `supports_requirement_ids` only.
- The numeric-target function (§10.7.1) is one function used by both `requirements.nfr_without_numeric_target` and the Phase 2 gate. Tests cover: a structured `threshold` set (including 0); a digit in the text; "p99 latency must be low" (passes); a number written as a word (does not pass); empty text; and that neither the check nor the gate ever reads `metric`, `unit`, or `scope` from text.
- Findings are facts: `fact_text` never contains verdict vocabulary; a finding carries no status and contributes nothing to any aggregate.
- Adding a new check kind is additive (configuration plus tests) and does not change the `StaticFinding` schema or version the API contract.
- Findings are computed from the immutable revision and are deterministic across runs.
- Findings are passed into the judge input and rendered in the scorecard separately from criteria.

**Evaluation**

- Evidence anchoring (§10.10): references resolve, excerpts must appear in the cited field, failing items are removed or repaired, and interviewer-generated text is never accepted as candidate evidence.
- Excerpt normalization (§10.10): quote, dash, ellipsis-character, Markdown-marker, and case differences match; elided excerpts match in order and fail below the segment minimum; a reference to a short field needs no excerpt; the displayed text always comes from the revision, never from the model.
- Scorecard fixture tests verify that facts and evidence match the underlying revision.
- Interrupted-evaluation recovery and retry; `calibration_status` resolution from the registry, including automatic reversion to unverified when versions change.

**Calibration harness**

- Fixture and expectation files validate against their schemas, and the runner, metrics, and report generation work end to end against a mocked gateway.

**Export and contracts**

- Export/restore, ID remapping, and additive semantics, including Deep Dive data.
- Pydantic and OpenAPI contract tests.
- Contract representability: the frozen artifact, graph, projection, snapshot, and judge-output schemas represent `docs/walkthrough/example.md` and `docs/walkthrough/walkthrough.md` without special cases. This test passes before the OpenAPI baseline is frozen (§16, Milestone 0), not only at milestone exit.

### Frontend

- Component tests for artifact editors, gate states, save states, and the submission flow.
- React Flow interaction tests for role-first node creation, custom components, node and edge Selection Inspector states, edge semantic styling, selection, and serialization through the explicit adapter.
- Deep Dive conversation state: draft, saved, submitting, and error indicators, plus retry, skip, revisit, and finish actions.
- Question-referenced nodes and edges can be highlighted without changing graph data.
- The candidate cannot accidentally submit through navigation or timer expiration.
- Entry effort (§6.8): a keyboard-only path can add a node, connect two nodes, edit a label, add an entity, and add an API operation; new elements are valid with only their minimum fields; optional sections are collapsed by default.
- Stale evaluations remain readable and visibly stale.
- Settings: per-provider key state, active-model selection, and the unverified-model warning; keys are never rendered after save.
- The scorecard shows the evaluating provider and model with its verification label.
- Layout checks target the supported desktop viewport (≥ 1280 × 720) only.
- Theme switching: light, dark, and OS-follow behavior; no flash on load; persistence when storage is unavailable; no hard-coded colors outside the token files. Key screens, including the canvas and the scorecard, are checked in both themes. A token-level test checks every semantic text/background pair in both themes against the contrast ratios in §6.2.

### End-to-end

At least one complete vertical-slice test must cover:

1. Create a session.
2. Ask clarifying questions.
3. Complete Phase 1 artifacts.
4. Add an entity and API operation.
5. Build a valid architecture graph.
6. Start Deep Dives and generate a probe using a mocked structured LLM response.
7. Verify that the probe references only real artifacts and is relevant to the current profile/context fixture.
8. Submit a candidate answer and verify it is saved before the follow-up operation.
9. Generate a contextual follow-up or close the probe and select another concern.
10. Modify the architecture and verify that subsequent interviewer context sees the new graph while the original probe context snapshot remains unchanged.
11. Finish Deep Dives or explicitly skip an available probe.
12. Review and confirm submission.
13. Create an immutable revision containing the full Deep Dive history.
14. Run evaluation against a deterministic mocked gateway.
15. Display the evidence-linked scorecard, including the evaluator and its verification label, and unlock the reference solution.
16. Edit the session and verify the old evaluation becomes stale without changing its revision.

## 16. Implementation milestones

The project should be delivered in vertical slices. Avoid building all infrastructure first and postponing the actual interview workflow. Dynamic Deep Dives are a V1 product capability, not a post-MVP enhancement. Judge quality is a gate, not late polish: the scorecard may be built over a mocked evaluation, but no real-provider evaluation is presented as authoritative until a calibration report exists for its `(provider, model, prompt, rubric)` combination or the product owner has recorded an explicit ship-unverified decision (§10.11). Calibration work overlaps the vertical slice rather than preceding it. A mocked gateway serves CI and early development, but it cannot stand in for the real provider on questions about generated language: whether questions are grounded, how often tier 2 rejects a question, and how often evidence is discarded. Those are answered only on the real provider, so a thin real-provider path for URL Shortener exists from Milestone 1.

Foundation work is scoped to what the current slice needs. Contracts not required by the current slice are frozen in a later milestone; the spec's contract requirements (§8.2, §8.3) still apply when each contract is introduced.

### 16.1 Human acceptance checkpoint

One human checkpoint gates widening. It is human work and is never assigned to an implementing agent.

**Checkpoint B — vertical-slice session.** After the vertical slice is complete, one human runs the full loop in the application, with clarifications and the Deep Dive on the real provider (the scorecard is still the mocked evaluation until Milestone 2): catalog → Phase 1 → Phase 2 → architecture canvas → a minimal Deep Dive → submission review and confirmation → evidence-anchored scorecard over an immutable revision. The session explicitly answers, and records findings on:

- whether the structured artifact workload is tolerable — time per phase, points of stall, any field the participant wanted to leave blank, and whether they would have abandoned;
- whether the participant used the optional structured NFR target fields, and whether the gate's "numeric target" message was clear (the evidence for or against requiring structured targets in a later revision);
- whether generated Deep Dive questions feel grounded in the submitted design rather than generic;
- whether the scorecard reads as evidence rather than a verdict.

These questions are deliberately deferred to Checkpoint B rather than tested earlier, because they require a human and a running UI. Checkpoint B gates widening to multiple problems (§16, Milestone 1). It also records the first tier-2 rejection rate observed on the real provider, so the lint rules are reviewed before they are relied on across three problems (§10.10).

**Early workload probe (Milestone 0).** Before frontend investment in the artifact editors, the owner enters `docs/walkthrough/example.md` into the cheapest available form (a spreadsheet, a text template, or the Stitch screens) and records time per phase, fields that felt redundant, and whether the order of entry felt natural. It is neither a gate nor a substitute for Checkpoint B. Its purpose is to set the entry-effort defaults in §6.8 before they are built. Findings go in `docs/walkthrough/workload-probe.md`. The board may waive the probe by recording the waiver in that file; the §6.8 defaults are then set from the walkthrough example and revisited at Checkpoint B. The probe is human work and is never run by an implementing agent in the board's place; an agent may only record the board's waiver.

**Walkthrough material.** The material under `docs/walkthrough/` (`example.md`, `walkthrough.md`) supports two Milestone 0 concerns — the contract-representability check (frozen narrow contracts can represent `example.md`) and the tier-1/tier-2 "read as written" checks, which become continuous unit tests rather than a one-time gate. It is not a checkpoint, is not subject to the held-out rule, and may live in the repository. It is a useful starting draft for the URL Shortener calibration fixtures (§10.11) but must be expanded with the required classes and accepted by the board under §10.11 before being used as fixtures.

### Milestone 0 — Narrow foundation, walkthrough checks, fixture authoring start

- Repository structure and development commands; frontend/backend scaffolding.
- Docker Compose and persistent mounts (data and secrets); SQLite migrations and health endpoint.
- Stitch design tokens (light and dark), theme switcher, and shared component foundation.
- **Freeze the narrow contracts the vertical slice needs, as one contract package** (one issue, one owner, one review, §17.2): artifact schemas (including `supports_requirement_ids`), `GraphDocument` / `GraphLayout` / `GraphContextProjection` (§8.3), `DesignContextProjection` with its golden file (§8.5), the evidence excerpt normalization (§10.10), the revision snapshot payload schema, judge input/output schemas, and probe/turn schemas. The contract-representability test (§15) passes before the OpenAPI baseline and CI workflow are frozen. Contracts not needed by the slice (export format, full catalog, settings) are frozen in later milestones.
- LLM gateway skeleton: named operation interfaces, the `ModelTransport` interface, the provider registry with DeepSeek enabled, capability tiers, pre-parse normalization (§10.1), and the LiteLLM transport pinned per §10.1 (ADR 0005), including the import-boundary, egress, and error-sanitization tests.
- Per-provider key store backend (§11) with the canary-key test, a key-store CLI and a settings CLI (provider, model) that the running application uses until the Settings screen exists in Milestone 4, and a CLI smoke call to DeepSeek using a stored key.
- Root `AGENTS.md`, `docs/` layout, ADR structure, and module boundaries including `deep_dives`, `llm_gateway`, and `calibration`; the spec slice map (§17.6) in use on every issue; and a `make hooks` target that installs `.githooks/` and configures the repository owner identity the hooks check.
- **Parallel work:** the board may run the early workload probe or record a waiver (§16.1); the URL Shortener calibration fixture set is drafted in human-readable form (§10.11) by the technical lead or agents and accepted by the board. Walkthrough material under `docs/walkthrough/` is authored or reviewed here and is used for the contract-representability check at exit (§16.1).

**Exit condition:** A local user can start the single-container application, open the themed shell, and persist a basic record across restarts; a CLI smoke call reaches DeepSeek using a key from the key store; the narrow contracts are frozen and **each can represent the walkthrough material in `docs/walkthrough/`** (§16.1), whose `DesignContextProjection` matches its checked-in golden file; the tier-1/tier-2 "read as written" checks over that material pass and are wired into the test suite; and the fixture set is under authoring.

### Milestone 1 — URL Shortener vertical slice (real-provider Deep Dive, mocked evaluation)

URL Shortener only. Automated tests and CI run against a mocked gateway. The running application uses the real provider for clarification and Deep Dives, with the key stored through the key-store CLI and the provider and model set through the settings CLI (there is no Settings screen until Milestone 4). Evaluation is mocked in this milestone and becomes real in Milestone 2.

- Problem catalog and session creation.
- Phase 1 requirements and clarifications, with tier-1 and tier-2 checks on clarification answers.
- Phase 2 entities and APIs.
- Phase 3 React Flow architecture canvas and deterministic structural gate: role-first palette, custom components, reusable Selection Inspector, edge rendering, and the compact legend (§4, §8.3).
- **Deliberately minimal Deep Dive** on this one problem with the Standard profile only: context builder consuming the shared `GraphContextProjection`; dynamic probe selection from a small set of URL Shortener concerns; candidate response persisted before the next turn; adaptive follow-up and close-probe operation; bounded budgets; idempotent endpoints; probe context snapshots; tier-1 and tier-2 validation; integrated workbench panel with contextual highlighting, retry, skip, revisit, and finish. The mocked gateway serves tests and CI; the running application uses the real provider.
- Submission review and explicit confirmation; immutable revision with both hashes.
- Scorecard UI over a **mocked evaluation**, including the evaluator and verification label and the stale variant. No aggregate score (§4).
- Entry-effort defaults per §6.8, informed by the early workload probe or the board's recorded waiver.
- Counters for tier-2 rejections by rule ID and for pre-parse normalization use (§10.1, §10.10), and a first small interviewer conformance run on the real provider (§10.11).
- **Checkpoint B** (§16.1) at exit.

**Exit condition:** A candidate can complete the full workflow on URL Shortener (clarifications and Deep Dive on the real provider, scorecard on the mocked evaluation), submit deliberately, and receive an evidence-anchored scorecard over an immutable revision; **one human has completed Checkpoint B and its findings are recorded, including the first tier-2 rejection rate on the real provider.**

### Milestone 2 — Judge calibration spike (real provider; overlaps Milestone 1)

May begin as soon as the narrow contracts are frozen and the URL Shortener fixture set exists in human-readable form. It does not wait for Milestone 1 to exit.

- **Fixture acceptance:** the board records acceptance of the URL Shortener fixture set (all four required classes plus Adversarial) and the held-out handling under §10.11; the set is converted mechanically to the frozen snapshot schema. If the board does not author a held-out fixture, the report states that no independent held-out fixture was used and the result is `unverified`.
- URL Shortener rubric, criterion definitions, and judge prompt.
- Headless `evaluate_revision` with schema validation, one constrained repair, and evidence anchoring (§10.10).
- Calibration runner, report format, and verified-model registry.
- ADR 0006: one judge call versus one call per dimension, decided from measured agreement and stability.
- Wire the real `evaluate_revision` into the scorecard flow for URL Shortener, labeled from the verified-model registry, replacing the mocked evaluation in the running application (the mock remains for CI).
- Report the anchoring discard and normalization-rescue rates (§10.10) in the calibration report.

**Exit condition:** A calibration report for the default model on the URL Shortener fixtures meets the gates in §10.11, **or** the product owner records an explicit decision, with reasons, to proceed with that model labeled `unverified`. The expected initial outcome is `unverified`; the decision is recorded either way, and the scorecard's verification label reflects it. The running application evaluates a URL Shortener session on the real provider end to end and shows the resulting label.

### Milestone 3 — Widen Deep Dives and the problem catalog

- Versioned problem knowledge profiles for Real-Time Chat and Distributed Lock Service, including stress scenarios and profile validation (§9, §14, §14.3).
- `InterviewerProfile` abstraction with Standard as the only enabled V1 profile.
- Extend the real-provider Deep Dives (running on URL Shortener since Milestone 1) across the §14.1 concern coverage for all three problems; tier-1 and tier-2 validation (§10.10); bounded budgets and the deterministic state machine; failure recovery and idempotent request handling.
- Evaluation integration over candidate-authored Deep Dive responses and architecture evolution, with interviewer messages excluded as candidate evidence.
- The full interviewer conformance suite (scripted candidate answers) and its first full report (§10.11), extending the small URL Shortener run from Milestone 1.

**Exit condition:** A candidate can complete a problem-specific, architecture-aware Deep Dive on the real provider across all three problems; questions reflect their actual design; follow-ups react to their answers; architecture changes persist; and the complete interaction is evaluated from an immutable revision.

### Milestone 4 — Product completeness

- Timed and untimed sessions and resume behavior.
- Attempt history and filtering.
- Versioned export and additive restore, including Deep Dive transcripts and context snapshots.
- Settings screen: multi-provider keys, active model, evaluation-model override, Custom entry, base URL, and verification labels (§11). It replaces the key-store and settings CLI as the primary path; the CLI remains.
- Finalize all three problem profiles and reference solutions, and the minimum calibration fixture sets for Real-Time Chat and Distributed Lock Service (§10.11).
- Accessibility refinements for the desktop workbench in both themes.

**Exit condition:** Groundwork is a usable local-first practice product, not just a demo of one problem.

### Milestone 5 — Hardening and portfolio release

- Recovery-path and idempotency tests.
- Knowledge-profile and prompt-version compatibility tests.
- Re-run calibration on the release candidate, update the verified-model registry, and publish the reports in the repository.
- Docker volume and backup documentation.
- Security review for the key store, the LiteLLM supply chain, prompt-injection boundaries, and loopback exposure.
- Performance and payload-size checks for React Flow graphs and LLM context construction.
- User-facing README, architecture overview, demo walkthrough, and an "Add a provider" guide with a registry template.
- Clean install, upgrade, export, and restore smoke tests.

**Exit condition:** A new user can clone the repository, configure a provider key, run Groundwork locally, complete a session including adaptive Deep Dives, export their data, add another provider, and understand the privacy boundary and what "verified" means.

## 17. Paperclip development workflow

Paperclip is used to coordinate the AI-assisted development team. It is not included in the Groundwork deployment and does not run inside the product.

### 17.1 Organization

Recommended initial team:

| Role | Main responsibility | Ownership boundary |
|---|---|---|
| Human board / product owner | Product direction, architecture approvals, acceptance, merge decisions, calibration fixtures (including the held-out set). | Final authority over scope and design decisions. |
| Technical Lead / Orchestrator | Decompose milestones, define issues, maintain architecture decisions, coordinate integration. | Contracts, cross-module design, task dependencies; should not casually rewrite every module. |
| Frontend Engineer | React application, Stitch implementation, artifact editors, React Flow workbench, Deep Dive conversation UI, frontend tests. | Frontend source and frontend test suite. |
| Backend Engineer | FastAPI modules, domain logic, SQLite, revision/evaluation workflow, adaptive Deep Dive orchestration, LLM gateway and LiteLLM transport, provider key store, calibration runner. | Backend source and backend tests. |
| QA / Reviewer | Test plans, acceptance verification, regression/security review, integration findings. | Primarily read-only review; changes only through separately assigned, scoped fixes. |

Start with this small team. Add specialists only when there is a sustained, independent workload that justifies them.

**Mapping to Paperclip.** Paperclip organizes agents as a strict tree: the first agent created is the CEO, the only agent with no manager, and every other agent reports to exactly one manager. Create the Technical Lead / Orchestrator as that first (CEO) agent and give it the display title "Technical Lead". The Frontend Engineer, Backend Engineer, and QA / Reviewer report to it. The human owner is the board: you approve the Technical Lead's strategic plan and each agent hire (Paperclip requires board approval for new agents by default; keep that on) and you hold final merge authority. Only the Technical Lead should have the capabilities to create agents and assign tasks.

### 17.2 Task and workspace rules

- Every implementation issue has one directly responsible agent.
- Each issue states scope, files/modules likely to change, dependencies, acceptance criteria, and required tests.
- Use Paperclip isolated Git workspaces for independent code changes that should be reviewed and merged separately.
- Use a shared/reused workspace only for tightly coordinated tasks where agents deliberately need the same evolving branch.
- Do not let two agents edit the same files concurrently.
- Establish and freeze the API contract before frontend/backend parallel implementation of a feature.
- Migrations, shared schemas, API contracts, dependency upgrades, and security-sensitive changes require explicit review.
- Agents must not merge directly into the protected integration branch unless the human owner explicitly authorizes it.
- Paperclip subtasks get their own isolated workspace, branched from the project's base. They do not inherit the parent's unmerged changes. A task that depends on another task's output (for example, frontend work that depends on a frozen contract) must not start until that output has been reviewed and merged into the base branch.
- Agents push their own branches to GitHub and open pull requests for review; the human owner reviews pull requests and holds final merge authority. Agents must not push directly to or merge the integration branch.
- An @-mention does not wake an agent. Assign the issue, or comment on an issue that is assigned to the agent.
- **Contract package.** The Milestone 0 narrow contracts (artifact schemas, `GraphDocument` / `GraphLayout` / `GraphContextProjection`, `DesignContextProjection`, snapshot payload, judge input/output, probe/turn schemas, excerpt normalization) are one cohesive issue with one owner and one review. It is merged before any frontend or backend work that depends on it is parallelized. Splitting it across agents multiplies the review load on the board and invites the shapes to drift.
- **Review capacity.** The board is the review bottleneck, because subtasks do not inherit unmerged sibling work. The Technical Lead opens issues only as fast as they can be reviewed: at most three issues awaiting board review at a time (an initial default, adjusted on measured turnaround), with closely related changes batched into one issue and one review.

### 17.3 Delegation pattern

**The first delegated implementation task is the Milestone 1 vertical slice**, not the full foundation and not the calibration harness. Foundation work is scoped to what the slice needs; later milestones widen. The technical lead freezes the narrow contracts listed in Milestone 0 before delegating frontend and backend implementation in parallel. The contract package (§17.2) is that prerequisite and is delegated first, as one issue.

A useful task hierarchy is:

`Groundwork product goal` → `Milestone` → `Feature issue` → `Implementation/review tasks`

For the adaptive Deep Dive milestone, the orchestrator should create at least these tasks:

1. **Shared domain contracts and ADRs** — freeze the narrow contracts in Milestone 0 (including `DesignContextProjection`, §8.5) and the remainder of §8.3, the Deep Dive state machine (§5.6), Pydantic schemas, idempotency, budgets, the artifact-reference model, and profile pinning before parallel implementation.
2. **Problem knowledge profiles** — define versioned concern profiles and fixtures for all three problems; do not create a static bank of complete questions.
3. **Backend context builder and probe orchestration** — serialize current artifacts/graph, select eligible concerns, call the gateway, validate output, and persist probes/context snapshots.
4. **Backend conversation and recovery** — persist candidate turns before LLM calls, generate follow-ups, enforce budgets/transitions, and handle retry/recovery.
5. **Frontend architecture canvas and Deep Dive workspace** — implement §4, §6.5, and §6.7 against the frozen contracts, including the explicit React Flow adapters, the Stitch-aligned interviewer panel, conversation composer, highlighting, progress, and completion state.
6. **Evaluation integration** — include candidate-authored responses and graph evolution in the immutable snapshot and rubric input; prevent interviewer messages from being treated as candidate evidence.
7. **QA and adversarial tests** — validate grounding, artifact references, hypothetical scenario labeling, prompt-injection resistance, duplicates, provider failures, and non-canonical architectures, and run the interviewer conformance suite (§10.11).
8. **Integration acceptance** — verify frontend TypeScript and backend Pydantic graph contracts remain aligned; run end-to-end graph editing, Deep Dive, and evaluation flows with deterministic mocked LLM responses; conduct a manual smoke test with a configured provider (DeepSeek by default).

The technical lead should freeze the interviewer API contract and sample problem-profile schema before delegating the frontend and backend implementation in parallel.

For the judge calibration milestone (Milestone 2), the orchestrator should create separate tasks for: (a) the URL Shortener rubric and judge prompt; (b) headless `evaluate_revision` with evidence anchoring; (c) the calibration runner, report format, and verified-model registry; and (d) the ADR on single versus per-dimension judging. The board owns the fixture set and records acceptance under §10.11; the technical lead or implementing agents may draft human-readable fixtures, starting during Milestone 0, but drafts are non-authoritative until the board records review or acceptance. Agents must not read or tune against the held-out fixture, and the acceptance calibration run is executed by the human owner. Checkpoint B (§16.1) is a human task and is never delegated. The contract-representability and tier-1/tier-2 checks in the Milestone 0 exit condition are implemented and executed by the implementing agent.

### 17.4 Repository instruction files

The repository root should contain a concise `AGENTS.md` describing:

- Groundwork's purpose and current milestone.
- The canonical product specification path (`docs/spec/spec.md`), that changes to it go through the same review as other work, and that agents read the sections their issue lists (§17.6), not the whole file.
- The design-system source path, selected Node-Graph G logo direction, and light and dark theme requirements (§6.2).
- The canonical `GraphDocument`/`GraphLayout`, `GraphContextProjection`, and `DesignContextProjection` contracts, React Flow adapter rule, and separate node/edge semantic fields.
- Architecture/module boundaries, including the bounded `deep_dives` orchestrator.
- The difference between Paperclip's development-time agent orchestration and Groundwork's runtime interviewer workflow.
- API contract rules.
- Development, test, lint, and type-check commands.
- Git/worktree and branch expectations, including commit attribution, the commit-message format, and the git hooks (`make hooks`).
- Security requirements, especially BYOK key handling and untrusted candidate content. Include the LiteLLM supply-chain rules (§10.1).
- LLM gateway operations and the interviewer/judge separation. Include the validation tiers (§10.10) and the rule that held-out calibration fixtures are never read by implementing agents.
- Definition of done for implementation tasks.

Keep detailed product requirements in this specification and more detailed technical decisions in focused documents under `docs/`. The root instruction file should point agents to those documents rather than duplicating the entire specification.

Claude Code reads `CLAUDE.md`, while Codex and several other tools read `AGENTS.md`. Keep `AGENTS.md` canonical and make `CLAUDE.md` a one-line file that imports it (`@AGENTS.md`). Paperclip also keeps a per-agent instruction bundle whose entry file is usually `AGENTS.md`. Use that for role-specific instructions (what the agent owns and must not touch) and have it point to the repository's `AGENTS.md` and docs; it does not replace the repository file.

Suggested documentation layout:

```text
docs/
  spec/
    spec.md
  design/
    design-system.md
    stitch/
  architecture.md
  api-contracts.md
  data-model.md
  graph-schema.md
  interviewer-orchestration.md
  llm-gateway.md
  judge-calibration.md
  problem-knowledge-profiles.md
  problem-authoring.md
  security-and-privacy.md
  walkthrough/
  adr/
    0001-modular-monolith.md
    0002-local-secret-files.md
    0003-immutable-evaluation-revisions.md
    0004-bounded-deep-dive-orchestration.md
    0005-litellm-transport-and-pinning.md
    0006-judge-call-structure.md
```

### 17.5 Human approval gates

The human owner should explicitly approve:

- Product scope or workflow changes.
- Cross-module architecture decisions.
- Changes to frozen API contracts.
- Database migration strategy and destructive data changes.
- Secret-management and privacy changes.
- Adding or upgrading LiteLLM or any other dependency that runs with access to provider credentials (§10.1).
- Changes to the judge prompt, rubric, or calibration thresholds, and acceptance of a calibration report (§10.11).
- New external services or deployment dependencies.
- Changes to interviewer policy/profile behavior that materially alter the interview experience.
- Final merges and releases.

In Paperclip these gates map to board approval of the Technical Lead's strategic plan, board approval of each agent hire, review and approval stages on issues, and budget-override approvals. Set a monthly budget for every agent: Paperclip warns at 80 % of the budget and pauses the agent at 100 %.

Paperclip should provide coordination and auditability, not remove human control over consequential engineering decisions.

### 17.6 Spec slices for implementing agents

The specification is one file so that each rule has one home (§0). It is also large, and an agent that loads all of it before every task spends attention on rules unrelated to its issue, and is more likely to over-abstract early or lose a rule that does matter. Agents therefore read a **slice**, not the whole file.

- Every issue carries a `Spec sections:` line naming the sections it needs, chosen by the Technical Lead from the map below. The agent reads §0, those sections, the Hard rules in `AGENTS.md` (which carry the cross-cutting invariants every slice must respect), and, for UI work, `docs/design/design-system.md` and the matching Stitch screens.
- An agent that needs a rule outside its slice follows the pointer in §0 or in the section it is reading, reads only that section, and notes it on the issue. If the slice looks wrong, it says so on the issue instead of reading the whole spec.
- Slices are references to section numbers, not copies. Extracts of the spec are not pasted or maintained elsewhere, because a copy drifts. As modules land, the per-module documents listed in §17.4 (`docs/graph-schema.md`, `docs/llm-gateway.md`, and so on) are written from the spec and become the agents' primary reference for that module, each linking back to its spec section.
- Slices follow the vertical order of delivery: a slice pulls in every layer it touches for one capability, rather than one layer across all features.
- The map is part of the specification. A revision that moves or adds a section updates the map in the same revision.

| Slice | Milestone | Sections (besides §0) |
|---|---|---|
| Contract package | 0 | §8 (all), §9, §10.10 (anchoring, normalization), §15 (graph, hash, projection, contracts) |
| Gateway and key store | 0–1 | §7, §10.1, §10.9, §11, §13, §15 (gateway, credentials) |
| Catalog, sessions, artifacts, graph persistence | 1 | §4 (Phases 1–3 artifacts and gates), §5.1–5.4, §8.3, §8.5, §9 (problem, session), §14 |
| Phase 1 clarification | 1 | §4 (Phase 1), §10.2, §10.10 (tiers 1–2), §14 |
| Workbench and canvas UI | 1 | §4 (canvas, legend), §5.1–5.2, §6 (all), §8.3 (adapter) |
| Deep Dive orchestration | 1 | §4 (Adaptive Deep Dives), §5.6–5.7, §8.1, §9 (probe, turn), §10.3–10.5, §10.9–10.10, §14 |
| Revisions and evaluation | 1–2 | §4 (Phase 4), §5.4, §8.3 (hashing), §8.5, §9 (revision, evaluation), §10.6–10.8, §10.10 |
| Calibration | 2 | §10.11, §14.3, §15 (calibration) |
| Product completeness | 4 | §5.3, §5.5, §6.4, §11 (Settings), §12 |

Held-out calibration fixtures are never part of any slice (§10.11).

## 18. Definition of done

Groundwork V1 is ready for a portfolio release when all of the following are true:

1. It runs locally in one Docker container with persistent data volumes, and supports a desktop browser at 1280 × 720 or larger.
2. A user can configure keys for one or more providers (DeepSeek enabled by default; others through registry entries or a Custom entry). Keys are stored one file per provider, never in SQLite or browser storage, and the canary-key test passes (§11).
3. The Problem Catalog offers URL Shortener, Real-Time Chat, and Distributed Lock Service.
4. A user can complete all four phases, including an architecture-aware, adaptive Deep Dive conversation.
5. Deep Dive questions are generated from the candidate's actual structured artifacts and semantic graph, guided by versioned problem knowledge profiles.
6. Follow-up questions react to candidate responses and the latest saved architecture; the interviewer asks one focused question at a time and respects bounded budgets.
7. The V1 Standard interviewer profile is versioned, persisted, and the only selectable mode. Future Guided and Senior/Staff modes are not presented as available.
8. The interviewer does not grade or automatically modify candidate work. Deterministic backend code controls state transitions, and model output passes the validation tiers in §10.10, with semantic properties measured rather than claimed.
9. The workbench follows the supplied Stitch design direction with cohesive light and dark themes and a working theme switcher, the selected Node-Graph G mark, and the canonical Groundwork wordmark, on desktop only.
10. The architecture canvas and graph model satisfy §4 and §8.3: React Flow is used only through the explicit adapter; node and edge fields are independent; the Selection Inspector is reusable; edge-pattern encodings are accessible; and non-canonical architectures are accepted.
11. The Deep Dive context builder and the evaluation judge consume the same versioned `DesignContextProjection` (§8.5), which embeds the `GraphContextProjection` (§8.3), and the projection's golden-file tests pass.
12. Immutable revisions store both hashes, and layout-only changes do not stale an evaluation (§8.3).
13. Deterministic gates validate completeness and graph structure without enforcing a canonical architecture.
14. Candidate Deep Dive responses, generated probes, context snapshots, and architecture changes are durably saved and included in the submitted revision.
15. Submission requires explicit review and confirmation.
16. Evaluations are tied to immutable, hashed revisions. Every displayed evidence reference resolves to an actual artifact in the evaluated revision and its excerpt is verified against that artifact; interviewer-generated text is never represented as candidate evidence. The scorecard presents criteria, statuses, evidence, and static findings (§10.7.1); static findings carry no status; V1 does not display an aggregate numeric score.
17. Evaluation-relevant edits after evaluation mark the previous evaluation stale without mutating it.
18. Reference solutions unlock after evaluation completes, regardless of the candidate's score.
19. Attempt history, timer persistence, JSON export, and additive restore work, including Deep Dive records.
20. The LLM gateway uses LiteLLM behind the transport interface; the import-boundary, egress, and telemetry tests pass; and LiteLLM is pinned in a hash-verified lockfile with an ADR (§10.1).
21. Calibration (§10.11): the full URL Shortener fixture set exists, with held-out handling per §10.11 — a set without a board-authored held-out fixture ships `unverified` rather than blocking release; a calibration report for the default model meets the gates (or the owner has recorded an explicit decision to ship it as unverified); the minimum sets exist for the other two problems; and the scorecard shows the evaluator and its verified/unverified label.
22. Automated tests cover the areas listed in §15.
23. Documentation explains local deployment, which host receives LLM requests and what is sent, key-store limitations, how to add a provider, backup and restore, interviewer behavior, the graph contract, how calibration works and how to run it, and the single-user security model.
24. The early workload probe and Checkpoint B (§16.1) are complete and their recorded findings are on file, including the first tier-2 rejection rate observed on the real provider and whether the structured artifact workload proved tolerable for a human, whether Deep Dive questions felt grounded in the submitted design, and whether the scorecard read as evidence rather than a verdict. The frozen narrow contracts are able to represent the walkthrough material in `docs/walkthrough/`, and the tier-1/tier-2 checks over that material pass in the test suite.

---

## 19. Reference material

- Google Stitch source bundles supplied for Groundwork's visual design: `stitch_system_design_interview_workbench-v1.zip` (logo directions and canvas flexibility/edge-semantics options) and `stitch_groundwork_canvas_design_system-v4.zip` (the design-system document and the workbench, inspector, component-picker, Deep Dive, brand-identity, catalog, history, settings, submission-review, and evaluation screens). The repository copy lives in `docs/design/` with an index in `docs/design/stitch/README.md`; dark-theme screens are added there alongside the light ones. Record the selected Node-Graph G direction and the finalized role-first palette and Selection Inspector design in that reference before frontend implementation is considered complete.
- Hello Interview, [System Design Delivery Framework](https://www.hellointerview.com/learn/system-design/in-a-hurry/delivery).
- Paperclip, [Core Concepts](https://docs.paperclip.ing/start/core-concepts).
- Paperclip, [Creating a company](https://docs.paperclip.ing/guides/board-operator/creating-a-company).
- Paperclip, [Agents (instructions, roles, permissions, hiring)](https://docs.paperclip.ing/guides/org/agents).
- Paperclip, [Execution Workspaces](https://docs.paperclip.ing/guides/projects-workflow/workspaces).
- LiteLLM, [Structured Outputs (JSON Mode)](https://docs.litellm.ai/docs/completion/json_mode).
- DeepSeek API, [JSON Output](https://api-docs.deepseek.com/guides/json_mode/).
- InfoQ, [LiteLLM supply chain attack](https://infoq.com/news/2026/03/litellm-supply-chain-attack/).

---

## Revision history

- **v3.16 — January 1, 2027:** Added Twitter Timeline to §14 and §14.1 as an additional practice problem outside the V1 release requirements. It ships `unverified`; an agent-authored Strong fixture draft is checked in and the remaining classes are pending. No contract, gate, or release criterion changed.

- **v3.15 — December 28, 2026:** Removed the release-checklist contradiction with the calibration milestones, found while resolving the Milestone 2 ordering-gate divergence: §18 item 21 required the URL Shortener fixture set to exist "with a held-out fixture," while Milestone 2 explicitly allows proceeding without a board-authored held-out fixture (the report states that none was used and the result is `unverified`). Item 21 now defers held-out handling to §10.11, the authoritative section: a set without a board-authored held-out fixture ships `unverified` rather than blocking release. Updated §18 item 21. Unchanged: the §10.11 gates, metrics, and class requirements as revised in v3.14, the verified-model registry, and everything else in v3.14.

- **v3.14 — December 28, 2026:** Resolved the §10.11 ordering-gate divergence found by Milestone 2 in favor of the complete class matrix, rather than the three-class reading of the previous eligibility sentence. The runner had required Strong, Mediocre, and Broken while treating Unconventional but valid as optional, and the previous eligibility text named Strong, Broken, and Unconventional with gates "on the classes present" — so a spec-eligible three-class set could never measure ordering, and a four-class set could pass without ever testing anti-conformity. Eligibility now requires all four ordering classes — Strong, Mediocre, Broken, and Unconventional but valid — restoring the three-point ordering (Strong ≥ Mediocre ≥ Broken) and the strong anti-conformity bound (Unconventional ≥ Mediocre); the manifest validator rejects a matrix missing any of the four classes (an authoring-time error) and any missing ordering edge, and the runner measures ordering only when all four classes are supplied to the run. Adversarial is now stated as required for `verified` — the injection gate is unmeasured and blocking without it, which the runner already enforced — replacing the "(recommended)" wording that contradicted the code. Open note: if the problem catalog grows beyond V1's three problems, injection testing may move to a shared cross-problem suite keyed to `(provider, model, judge-prompt version)`, with the scorecard's verification text disclosing that basis; that is a future registry-semantics decision, not a V1 change. Updated §10.11 (class table, expectation file, ordering and injection metrics, initial scope). Unchanged: gate thresholds and the other metrics, the fixtures and expectations themselves, the held-out rules, the verified-model registry, and everything else in v3.13.

- **v3.13 — December 24, 2026:** Generalized problem-profile reference solutions. A `ReferenceSolution` now carries restated requirements, an ordered list of problem-authored sections (`key`, `title`, `content`), alternatives/trade-offs, and strong Deep Dive coverage; the scorecard renders authored section titles generically instead of URL Shortener-specific labels. Profile `schema_version` is 2: the parser accepts only supported versions and rejects unsupported versions, unknown fields, and duplicate section keys, and version 1 profiles are not supported. No database migration is needed because sessions pin only version references and evaluations do not persist the profile document. Updated §9, §14, §14.2, and §14.3. Unchanged: reference solutions remain educational and unlock only after evaluation; calibration, judge/interviewer separation, and everything else in v3.12.

- **v3.12 — December 6, 2026:** Allowed the technical lead or implementing agents to draft calibration fixtures under a board-owned acceptance path (§10.11). Drafts stay non-authoritative until the board records either a review, which preserves the `verified` path, or unreviewed acceptance, which caps the set at `unverified` and is recorded in the calibration report and verified-model registry notes; the judge model never generates fixtures. A set without a board-authored held-out fixture must report that no independent held-out fixture was used and `unverified`, and agent-drafted fixtures must be labeled `unverified` in the scorecard text. Allowed the board to waive the early workload probe by recording the waiver in `docs/walkthrough/workload-probe.md`, with the §6.8 defaults set from the walkthrough example and revisited at Checkpoint B; no agent runs the probe in the board's place (§16.1, §17.3). Updated the Milestone 0/2 fixture and probe references for consistency. Unchanged: the calibration gates and metrics, the held-out exclusion from the repository and agent workspaces, the graph contract and validation tiers, and everything else in v3.11.

- **v3.11 — December 6, 2026:** Defined how a numeric NFR target is recognized (§4, §10.7.1), closing a gap the Milestone 0 contract work found: one lexical presence function (a set, non-null and non-empty, structured `threshold`, else a digit in the text), shared by the `requirements.nfr_without_numeric_target` finding and the Phase 2 gate, never recovering metric, threshold, unit, or scope from prose. Kept the optional structured NFR fields (`metric`, `threshold`, `unit`, `scope`) unchanged and optional (§4, §6.8, §8.5). Required `fact_text` to claim only what was tested. Added tests (§15) and a Checkpoint B question (§16.1) so a later revision can require structured targets on evidence. Unchanged: everything else in v3.10.
- **v3.10 — December 6, 2026:** Replaced the note that publishing branches to GitHub is a human step (§17.2). Agents now push their own branches and open pull requests for review; the human owner reviews pull requests and holds final merge authority, and agents must not push directly to or merge the integration branch. This reflects the GitHub connection now available and does not change the merge-authority rule. Unchanged: everything else in v3.9.
- **v3.9 — December 5, 2026:** Colour semantics made explicit (§6.2): PASS/PARTIAL/FAIL map to `success`/`warning`/`error`, the HYPOTHETICAL label uses `info`, static findings are neutral, and amber also covers the PARTIAL verdict and the unverified-evaluator notice. Contrast target stated as WCAG 2.2 AA in both themes with a token-level test (§6.2, §15), after finding that the light-theme `success`, `warning`, and `info` values fall to about 3:1 on dark surfaces. Design system and Stitch screens updated to match (`docs/design/design-system.md`, Stitch bundle v5). Unchanged: everything else in v3.8.
- **v3.8 — December 5, 2026:** Added the `DesignContextProjection` (§8.5): one deterministic, versioned, typed model input covering all artifacts and the graph, consumed by both interviewer and judge, with golden-file tests; projection versions and a fingerprint are recorded on probes and evaluations but are not hash inputs. Defined the edge direction convention (§8.3), made `graph.orphan_node` use entry nodes (`client`, `external_system`) and skip when none exist, and tied `requirements.unlinked_api` to a named optional `supports_requirement_ids` field (§4, §10.7.1). Made evidence anchoring robust: versioned excerpt normalization, elision, optional excerpts for short fields, display from the revision, candidate-role rule (§10.10). Added gateway pre-parse normalization for fenced or wrapped JSON that does not consume the repair attempt (§10.1). Tier-2: allowed-quantities list in the prompt, per-rule configuration, rejection counters, and owner review of the first measured rate (§10.3, §10.10). Added entry-effort requirements (§6.8) and an early human workload probe. Resequenced milestones: a thin real-provider path for URL Shortener Deep Dives from Milestone 1 (key and provider set by CLI), real evaluation wired into the app in Milestone 2, Checkpoint B on the real provider, and a first small conformance run at Milestone 1 exit. Contracts are delivered as one contract package, with a review-capacity limit (§17.2). Added spec slices so agents read only the sections their issue lists (§17.6). Clarified what the `verified` label claims (§10.11). Added `make hooks` and the commit-attribution section requirements (§16, §17.4). Revision history reordered newest first. Unchanged: the validation tiers' structure, the calibration gates, dual hashing, the key store, the Deep Dive state machine, and the privacy rules.
- **v3.7 — December 5, 2026:** Added static findings (§10.7.1) — deterministic facts about the immutable revision, supplied to the judge and displayed separately from criteria, never carrying a status and never gating. The `StaticFinding` container is generic and versioned; the check-kind set is versioned application configuration, so new kinds are additive and do not version the contract. V1 ships four check kinds (`graph.orphan_node`, `requirements.unlinked_api`, `requirements.nfr_without_numeric_target`, `deep_dives.unanswered_probe`). Tier-2 false positives are now measured alongside false negatives (§10.10, §10.11) because a rejected question is a visible failure to the candidate. Deferred items and permanent non-goals recorded outside the spec in `docs/deferred-static-analysis.md`. Unchanged: vertical-slice sequencing, the calibration gate and its metrics, the graph contract and dual hashing, the key store, and all v3.4–v3.6 decisions.
- **v3.6 — December 5, 2026:** Removed Checkpoint A as a named checkpoint. Its two autonomous-mode functions are absorbed: contract representability becomes a Milestone 0 exit condition, and the tier-1/tier-2 "read as written" checks become continuous unit tests. The human-workload question, which autonomous mode could not measure, is formally deferred to Checkpoint B, which now explicitly must answer it alongside Deep Dive groundedness and scorecard legibility. Walkthrough material moves from `docs/checkpoint-a/` to `docs/walkthrough/` and remains a calibration-fixture seed. §16.1 renamed to a single human checkpoint. Unchanged: vertical-slice sequencing, the calibration gate, the graph contract and dual hashing, the validation tiers, the key store, and all v3.4/v3.5 decisions other than the Checkpoint A removal.
- **v3.5 — December 5, 2026:** Checkpoint A (§16.1) may run in autonomous mode when no human is available during implementation. Autonomous mode audits specification completeness and internal consistency of the walkthrough material; it explicitly does not measure human workload, question groundedness, or scorecard legibility, and those questions are deferred to the human Checkpoint B as recorded deferred items. Blocking defects gate Milestone 1 in either mode; non-blocking findings and deferred questions do not. Unchanged: vertical-slice sequencing, the calibration gate, and all other v3.4 decisions.
- **v3.4 — December 5, 2026:** Milestones restructured so a runnable mocked vertical slice lands as early as possible and a human session gates widening. Fixture authoring starts in Milestone 0, is authored human-readable first, and is converted mechanically after the snapshot schema freezes. Calibration overlaps the vertical slice, and `unverified` is the expected initial state. Added §16.1 human acceptance checkpoints (paper walkthrough before UI investment; vertical-slice session at Milestone 1 exit). Added §14.3 problem-authoring guidance. The vertical slice includes a deliberately minimal Deep Dive on one problem with a mocked gateway. Aggregate numeric score removed from V1 display. Unchanged: the graph contract and dual hashing (§8.3), validation tiers and evidence anchoring (§10.10), the calibration gate and its metrics (§10.11), the key store (§11), the Deep Dive state machine (§5.6), the theme requirements (§6.2), and the privacy rules (§13).
- **v3.3 — December 5, 2026:** Dark theme added to V1 scope (§6.2 Themes, tests, milestones, definition of done), with a header theme switcher that follows the OS on first load; stale statements about missing Settings and Deep Dive screens removed now that the v4 bundle includes them; Stitch references updated to v4.
- **v3.2 — December 5, 2026:** Body font updated to Commissioner to match the v4 design bundle; Paperclip section aligned with Paperclip's current model (CEO as the Technical Lead, board approvals, budgets, subtask workspace rules, `CLAUDE.md` import, `@`-mention behavior); documentation layout now uses `docs/spec/spec.md` and `docs/design/`; held-out calibration fixtures must be kept outside the repository and agent workspaces; Paperclip references updated to docs.paperclip.ing.
- **v3.1 — December 4, 2026:**
  - Scope: desktop-only; mobile and narrow-viewport layouts removed.
  - Gateway: rebuilt on LiteLLM behind a transport interface, with structured-output capability tiers, a provider registry, and supply-chain rules.
  - Credentials: the key store now holds one secret file per provider.
  - Validation: model-output checks split into structural, lint, and semantic tiers; judge evidence now requires verbatim, verifiable excerpts.
  - Judge quality: added the calibration gate (fixture classes, metrics, verified-model registry) and a new Milestone 1 spike. The fixtures themselves are not included.
  - Stress scenarios: now defined in the problem profile and required to exceed their baseline, fixing an example that restated a declared fact.
  - Structure: repeated graph rules consolidated into §8.3 with a conventions table; stray empty block and duplicate rule before §18 removed; revision history moved to the end.
- **v3 — December 4, 2026:** Selected the Node-Graph G brand direction; specified the role-first component palette and reusable Selection Inspector; defined orthogonal node and edge metadata; introduced a versioned canonical `GraphDocument`/`GraphLayout` contract independent of React Flow and a shared `GraphContextProjection`; required the Deep Dive interviewer and evaluation judge to consume the same normalized semantic graph projection; separated full-snapshot integrity hashing from evaluation-relevant semantic hashing and updated tests, milestones, and Paperclip task boundaries.
- **v2 — December 4, 2026:** Promoted adaptive, architecture-aware Deep Dives to V1 and defined the bounded interviewer workflow.
