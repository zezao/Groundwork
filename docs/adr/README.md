# Architecture decision records

Architecture decisions live here, one file per decision. See spec §17.4 for the
canonical list. A record states its status; only the human owner accepts
cross-module architecture decisions (spec §17.5).

| ADR | Title | Status |
|---|---|---|
| 0001 | Modular monolith | Accepted |
| 0002 | Local secret files | Accepted |
| 0003 | Immutable evaluation revisions | Accepted |
| 0004 | Bounded Deep Dive orchestration | Accepted |
| 0005 | LiteLLM transport and pinning | Accepted |
| 0006 | Judge call structure | Accepted |
| 0007 | Judge prompt version 2: one decision order per criterion | Proposed |
| 0008 | Judge rubric version 2: observable status boundaries | Proposed |
| 0009 | Judge prompt version 3: literal boundary tie-breakers | Proposed |

Records up to 0006 are accepted. Records 0007, 0008, and 0009 are proposed and
become accepted when the human owner merges them (spec §17.5).
