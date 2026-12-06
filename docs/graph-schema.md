# Graph schema

Canonical rules: `docs/spec/spec.md` §8.3. Implementation:
`backend/src/groundwork/contracts/graph.py` and `projection.py`. Aligned
frontend types: `frontend/src/contracts/index.ts`.

Status: **frozen for V1** (`GRAPH_SCHEMA_VERSION = 1`,
`GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION = 1`). React Flow is an adapter over
these models; raw React Flow objects never become the API or persisted
contract.

## GraphDocument

```
GraphDocument { schema_version, nodes[], edges[] }
```

Each node keeps these independent dimensions:

| Field | Required | Notes |
|---|---|---|
| `id` | yes | Stable graph ID. |
| `role` | yes | Curated role or `custom`. |
| `custom_role_name` | only for `custom` | Must be null for known roles. |
| `label` | yes | Candidate-defined display title. |
| `technology` | no | Implementation descriptor; never required, never determines role. |
| `subtitle` | no | Short contextual detail. |
| `icon_key` | no | Presentation only; excluded from projections and the semantic hash. |
| `annotations` | no | Candidate-authored notes. |

Each edge keeps these independent dimensions:

| Field | Required | Notes |
|---|---|---|
| `id` | yes | Stable graph ID. |
| `source_node_id` / `target_node_id` | yes | Directed endpoints. |
| `label` | no | Short flow/action label. |
| `protocol` | no | `{kind, custom_name}`; `custom_name` required only for `kind = custom`. |
| `interaction_pattern` | yes (defaults to `unspecified`) | `synchronous`, `asynchronous`, `streaming`, `custom`, `unspecified`. `custom` requires `custom_interaction_name`, stored independently of protocol. |
| `purpose` | no | Replication, cache lookup, fan-out, health check, and so on. |
| `annotations` | no | Delivery, ordering, consistency, retry, failure notes. |

**Independence rule.** Node role, label, technology, and annotations are
separate values; so are edge label, protocol, interaction pattern, purpose, and
annotations. There is no overloaded `type` or `connection_type`. A protocol
describes technology and does not imply synchronous/asynchronous behavior.

## Edge direction convention

An edge points in the direction the interaction is initiated or the message is
delivered:

- request/response: caller → callee (the response is not a separate edge);
- messaging: producer → broker/queue, and broker/queue → each consumer, even
  when the consumer pulls.

Structural validation never rejects a graph for drawing an edge the other way;
the convention is the candidate's to apply. Direction-dependent checks state
exactly what they compute.

## GraphLayout

`GraphLayout { schema_version, positions: { node_id: { x, y } } }`. It is
persisted separately from the semantic graph and is the only place node
positions live. Viewport pan/zoom, selection, hover, focus, measured
dimensions, and temporary highlights are not stored in either the document or
the layout.

## GraphContextProjection

Derived from `GraphDocument`, with every semantic field above except
`icon_key`. Node and edge lists are sorted by ID. The Deep Dive context builder
and the judge consume this same projection; neither builds an independent
interpretation from React Flow objects. Candidate text is carried only in
typed fields and is treated as data.

## Deterministic validation

`validate_graph_structure(document)` checks structure, not architecture
quality:

- supported `schema_version`;
- unique node IDs and unique edge IDs;
- every edge references existing endpoints;
- self-connections rejected (**V1 documented policy**);
- known role/protocol/interaction values valid, and custom values carry their
  required display names;
- required node labels present;
- at least one connected component with two or more nodes.

It never rejects an unexpected technology, topology, role outside the curated
palette, or number of components. Payload bounds are enforced by the field
constraints (`MAX_NODES`, `MAX_EDGES`, annotation limits).

### Draft saves versus the gate

`groundwork.graph.service` splits the frozen validator's output for the draft
API. A saved artifact is not necessarily complete (spec §5.2), so the
connected-component minimum (`graph.no_connected_component`) is owned by the
Phase 3 gate and does not block a save. Every other structural error is a hard
draft defect and rejects the save. Layout positions must name existing nodes and
use the supported layout version. The combined document-plus-layout payload is
also capped by `MAX_GRAPH_PAYLOAD_BYTES`.

## Adapters

- `GraphDocument` + `GraphLayout` → React Flow nodes/edges for rendering/editing.
- React Flow change events → validated domain operations applied to the
  document and layout.

The adapter is frontend code. The backend API and persistence use only the
contracts in this document.

## Versioning and hashing

`schema_version` is always serialized. Version and hashing rules are in
`docs/hash-contract.md`; in short, `content_hash` covers layout and `icon_key`,
`semantic_content_hash` does not, and neither projection version is a hash
input.
