"""Read ``docs/walkthrough/example.md`` into the frozen artifact contracts.

The walkthrough is the representability target for Milestone 0. Parsing it,
rather than hand-encoding it, keeps the golden file honest: changing the
example changes the material the contracts must represent. Nothing here is
example-specific beyond the document's own section layout.

IDs the walkthrough does not provide are derived deterministically and recorded
as invented conventions in ``docs/contracts.md``:

* API operation IDs are ``api_<method>_<path-slug>``.
* Entity IDs are the entity name, lowercased with spaces replaced by ``_``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from groundwork.contracts import (
    ApiInterfaceType,
    ApiOperation,
    Assumption,
    EdgeProtocol,
    Entity,
    EntityField,
    Estimate,
    FunctionalRequirement,
    GraphDocument,
    GraphEdge,
    GraphLayout,
    GraphNode,
    InteractionPattern,
    NodePosition,
    NodeRole,
    NonFunctionalRequirement,
    Priority,
    ProtocolKind,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
EXAMPLE_PATH = REPO_ROOT / "docs" / "walkthrough" / "example.md"

_DASH = "\u2014"


@dataclass
class ExampleMaterial:
    functional_requirements: list[FunctionalRequirement] = field(default_factory=list)
    non_functional_requirements: list[NonFunctionalRequirement] = field(default_factory=list)
    assumptions: list[Assumption] = field(default_factory=list)
    estimates: list[Estimate] = field(default_factory=list)
    entities: list[Entity] = field(default_factory=list)
    api_operations: list[ApiOperation] = field(default_factory=list)
    graph_document: GraphDocument = field(
        default_factory=lambda: GraphDocument(nodes=[], edges=[])
    )
    graph_layout: GraphLayout = field(default_factory=GraphLayout)


def load_example(path: Path = EXAMPLE_PATH) -> ExampleMaterial:
    text = path.read_text(encoding="utf-8")
    material = ExampleMaterial()

    for cells in _table(_section(text, "Functional requirements")):
        if cells[0] == "ID":
            continue
        material.functional_requirements.append(
            FunctionalRequirement(id=cells[0], priority=Priority(cells[1]), text=cells[2])
        )

    for cells in _table(_section(text, "Non-functional requirements")):
        if cells[0] == "ID":
            continue
        material.non_functional_requirements.append(
            NonFunctionalRequirement(id=cells[0], text=cells[1])
        )

    for cells in _table(_section(text, "Assumptions")):
        if cells[0] == "ID":
            continue
        material.assumptions.append(Assumption(id=cells[0], text=cells[1]))

    for cells in _table(_section(text, "Capacity estimates")):
        if cells[0] == "ID":
            continue
        material.estimates.append(Estimate(id=cells[0], text=cells[1]))

    material.entities = _parse_entities(_section(text, "Entities"))
    material.api_operations = _parse_api_operations(_section(text, "API operations"))
    material.graph_document = _parse_graph(text)
    material.graph_layout = GraphLayout(
        positions={
            node.id: NodePosition(x=float(index * 220), y=120.0)
            for index, node in enumerate(material.graph_document.nodes)
        }
    )
    return material


def _section(text: str, heading: str) -> list[str]:
    lines = text.splitlines()
    start = None
    for index, line in enumerate(lines):
        if line.strip() in {f"# {heading}", f"## {heading}", f"### {heading}"}:
            start = index + 1
            break
    if start is None:
        raise ValueError(f"heading not found in example.md: {heading}")
    collected: list[str] = []
    for line in lines[start:]:
        if re.match(r"^#{1,3} ", line):
            break
        collected.append(line)
    return collected


def _table(lines: list[str]) -> list[list[str]]:
    rows: list[list[str]] = []
    for line in lines:
        if not line.strip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells and all(re.fullmatch(r":?-+:?", cell) for cell in cells):
            continue
        rows.append(cells)
    return rows


def _parse_entities(lines: list[str]) -> list[Entity]:
    entities: list[Entity] = []
    current: Entity | None = None
    for line in lines:
        stripped = line.strip()
        bold = re.fullmatch(r"\*\*(.+?)\*\*", stripped)
        if bold is not None:
            name = bold.group(1).strip()
            current = Entity(id=_slug(name), name=name)
            entities.append(current)
            continue
        if not stripped.startswith("- ") or current is None:
            continue
        body = stripped[2:].strip()
        key_match = re.fullmatch(r"key:\s*\((.*)\)", body)
        if key_match is not None:
            current.keys.extend(
                part.strip() for part in key_match.group(1).split(",") if part.strip()
            )
            continue
        field_match = re.fullmatch(r"(.+?)\s*\((.+)\)", body)
        if field_match is None:
            continue
        name = field_match.group(1).strip()
        parts = [part.strip() for part in field_match.group(2).split(",")]
        field_type = parts[0]
        rest = parts[1:]
        nullable = "nullable" in rest
        constraints = [part for part in rest if part != "nullable"]
        current.fields.append(
            EntityField(
                name=name,
                type=field_type,
                nullable=nullable,
                constraints=constraints,
            )
        )
    return entities


def _parse_api_operations(lines: list[str]) -> list[ApiOperation]:
    operations: list[ApiOperation] = []
    current: dict[str, object] | None = None
    for line in lines:
        stripped = line.strip()
        header = re.fullmatch(
            r"\*\*([A-Z]+)\s+(\S+)\*\*\s*[\u2014-]\s*(.+)", stripped
        )
        if header is not None:
            if current is not None:
                operations.append(_build_operation(current))
            current = {
                "method": header.group(1),
                "path": header.group(2),
                "purpose": header.group(3).strip(),
            }
            continue
        if current is None or not stripped.startswith("- "):
            continue
        key, _, value = stripped[2:].partition(":")
        key = key.strip()
        value = value.strip()
        if key == "supports":
            current["supports"] = [
                part for part in re.split(r"[,\s]+", value) if part
            ]
        elif key in {
            "request",
            "response",
            "auth",
            "idempotency",
            "consistency",
            "error_semantics",
            "pagination",
            "ordering",
        }:
            current[key] = value
    if current is not None:
        operations.append(_build_operation(current))
    return operations


def _build_operation(values: dict[str, object]) -> ApiOperation:
    method = str(values["method"])
    path = str(values["path"])
    return ApiOperation(
        id=f"api_{method.lower()}_{_path_slug(path)}",
        interface_type=ApiInterfaceType.REST,
        method=method,
        path_or_name=path,
        purpose=str(values["purpose"]),
        supports_requirement_ids=values.get("supports"),  # type: ignore[arg-type]
        request=_strip_code(values.get("request")),  # type: ignore[arg-type]
        response=_strip_code(values.get("response")),  # type: ignore[arg-type]
        auth=_strip_code(values.get("auth")),  # type: ignore[arg-type]
        idempotency=_strip_code(values.get("idempotency")),  # type: ignore[arg-type]
        error_semantics=_strip_code(values.get("error_semantics")),  # type: ignore[arg-type]
        consistency=_strip_code(values.get("consistency")),  # type: ignore[arg-type]
        pagination=_strip_code(values.get("pagination")),  # type: ignore[arg-type]
        ordering=_strip_code(values.get("ordering")),  # type: ignore[arg-type]
    )


def _strip_code(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    if len(stripped) >= 2 and stripped.startswith("`") and stripped.endswith("`"):
        return stripped[1:-1]
    return stripped


def _path_slug(path: str) -> str:
    without_params = re.sub(r"[{}]", "", path)
    parts = [part for part in re.split(r"[/_]+", without_params) if part]
    return "_".join(parts) or "root"


def _parse_graph(text: str) -> GraphDocument:
    phase_three = _section(text, "Phase 3 \u2014 Architecture")
    nodes = _parse_nodes(phase_three)
    edges = _parse_edges(phase_three)
    return GraphDocument(nodes=nodes, edges=edges)


def _parse_nodes(lines: list[str]) -> list[GraphNode]:
    rows = _after_label(lines, "Nodes:")
    nodes: list[GraphNode] = []
    for cells in rows:
        if cells[0] == "id":
            continue
        annotations = [] if _is_empty(cells[5]) else [cells[5]]
        nodes.append(
            GraphNode(
                id=cells[0],
                role=NodeRole(cells[1]),
                label=cells[2],
                technology=_none_if_empty(cells[3]),
                subtitle=_none_if_empty(cells[4]),
                annotations=annotations,
            )
        )
    return nodes


def _parse_edges(lines: list[str]) -> list[GraphEdge]:
    rows = _after_label(lines, "Edges:")
    edges: list[GraphEdge] = []
    for cells in rows:
        if cells[0] == "id":
            continue
        source, _, target = cells[1].partition("\u2192")
        edges.append(
            GraphEdge(
                id=cells[0],
                source_node_id=source.strip(),
                target_node_id=target.strip(),
                label=_none_if_empty(cells[2]),
                protocol=(
                    None
                    if _is_empty(cells[3])
                    else EdgeProtocol(kind=ProtocolKind(cells[3]), custom_name=None)
                ),
                interaction_pattern=InteractionPattern(cells[4]),
                purpose=_none_if_empty(cells[5]),
            )
        )
    return edges


def _after_label(lines: list[str], label: str) -> list[list[str]]:
    for index, line in enumerate(lines):
        if line.strip() == label:
            chunk: list[str] = []
            started = False
            for following in lines[index + 1 :]:
                if following.strip().startswith("|"):
                    started = True
                    chunk.append(following)
                elif started:
                    break
                elif following.strip():
                    continue
            return _table(chunk)
    raise ValueError(f"graph label not found in example.md: {label}")


def _is_empty(value: str) -> bool:
    return value.strip() in {"", "-", _DASH}


def _none_if_empty(value: str) -> str | None:
    return None if _is_empty(value) else value


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
