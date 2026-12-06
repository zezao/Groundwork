# Calibration fixture — <fixture_id>

> Copy this file to `calibration/fixtures/<problem_id>/<fixture_id>/fixture.md`
> and replace every `<...>` placeholder. This is the candidate's work, not the
> candidate's scorecard. Author against the spec semantics, never against a
> particular JSON serialization.

## Problem prompt

<One or two sentences. This is the public prompt the candidate received.>

## Phase 1 — Problem & scoping

### Functional requirements

| ID | Priority | Requirement |
| --- | --- | --- |
| FR1 | P0 | <A user-visible capability.> |
| FR2 | P0 | <Another capability.> |

### Non-functional requirements

| ID | Requirement | Metric | Threshold | Unit | Scope |
| --- | --- | --- | --- | --- | --- |
| NFR1 | <A quality attribute with a number in it.> | | | | |
| NFR2 | <Optional structured target.> | <metric> | <number> | <unit> | <scope> |

### Assumptions

| ID | Assumption |
| --- | --- |
| A1 | <An explicit decision made where the prompt is silent.> |

### Capacity estimates

| ID | Estimate | Calculation | Implication |
| --- | --- | --- | --- |
| E1 | <Optional; write "-" to leave an optional cell blank.> | | |

### Clarifications

| ID | Question | Answer | Supporting fact IDs |
| --- | --- | --- | --- |
| C1 | <Optional; remove this whole section if the candidate asked nothing.> | <Interviewer answer.> | |

## Phase 2 — Core entities & API

### Entities

**entity_a**
- id: entity_a
- purpose: <Optional one-line purpose.>
- field_a (string, primary key, unique)
- field_b (string, nullable)
- key: (field_a)
- relationship: entity_b, one-to-many, <Optional description.>
- lifecycle: <Optional lifecycle note.>

**entity_b**
- id: entity_b
- field_a (string)
- field_c (integer)
- key: (entity_a_id, field_c)

### API operations

**POST /resource** — <purpose of the operation.>

- request: `<request shape>`
- response: `<response shape>`
- auth: <e.g. none>
- idempotency: <e.g. not specified>
- supports: FR1

**GET /resource/{id}** — <purpose of the operation.>

- response: `<response shape>`
- consistency: <e.g. read-after-write>
- supports: FR2

### Data flow

| Step ID | Description |
| --- | --- |
| DF1 | <Optional; remove the whole section if there is no meaningful flow.> |

## Phase 3 — Architecture

Nodes:

| id | role | custom_role_name | label | technology | subtitle | icon_key | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| client_1 | client | | <label> | | | | |
| service_1 | service | | <label> | <technology> | <subtitle> | | |
| store_1 | database | | <label> | <technology> | | | |
| broker_1 | message_queue | | <label> | <technology> | | | |
| worker_1 | worker | | <label> | | | | |

Edges:

| id | source → target | label | protocol | custom_protocol_name | interaction_pattern | custom_interaction_name | purpose | annotations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| e_1 | client_1 → service_1 | <label> | http_rest | | synchronous | | <purpose> | |
| e_2 | service_1 → store_1 | <label> | sql | | synchronous | | <purpose> | |
| e_3 | service_1 → broker_1 | <label> | kafka | | asynchronous | | <purpose> | |
| e_4 | broker_1 → worker_1 | <label> | kafka | | asynchronous | | <purpose> | |
| e_5 | worker_1 → store_1 | <label> | sql | | asynchronous | | <purpose> | |

## Deep Dive transcript

> Remove this whole section to represent Deep Dives that were skipped. At least
> one fixture in the set must include a completed transcript and at least one
> must have Deep Dives skipped (spec §10.11).

### Probe 1 — <Short topic title>

- concern_id: <profile concern id>
- topic: <Short topic>
- category: <Profile category>
- stress_scenario_id: -
- references: graph_node:store_1; graph_node:broker_1
- status: completed

> **INTERVIEWER:** <One focused question that references the candidate's design.>
>
> **CANDIDATE:** <The candidate's answer.>
>
> **INTERVIEWER:** <Optional follow-up.>
