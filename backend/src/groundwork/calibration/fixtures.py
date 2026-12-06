"""Parse human-readable calibration fixture documents into frozen contracts.

The candidate document mirrors the walkthrough layout the board already reads:
Phase 1 tables, Phase 2 entity/API blocks, a Phase 3 node/edge table, and an
optional Deep Dive transcript. Every field is authored as Markdown; no Python
or JSON is required. The parser is strict on purpose: an unknown column, an
unrecognized bullet, or a missing section produces a line-addressed error with
a hint rather than being silently ignored.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from groundwork.contracts import (
    ApiInterfaceType,
    ApiOperation,
    ArtifactRef,
    Assumption,
    ClarificationExchange,
    DataFlow,
    DataFlowStep,
    EdgeProtocol,
    Entity,
    EntityField,
    EntityRelationship,
    Estimate,
    FunctionalRequirement,
    GraphDocument,
    GraphEdge,
    GraphNode,
    InteractionPattern,
    NodeRole,
    NonFunctionalRequirement,
    Priority,
    ProbeStatus,
    ProtocolKind,
    TurnRole,
)

from .errors import CalibrationInputError, ValidationIssue
from .markdown import (
    Line,
    MarkdownDocument,
    Section,
    Table,
    TableRow,
    is_blank_marker,
    join_body,
    parse_table,
)
from .refs import parse_artifact_refs

FIXTURE_FILENAME = "fixture.md"
EXPECTATIONS_FILENAME = "expectations.md"

_EnumT = TypeVar("_EnumT", bound=str)
_ModelT = TypeVar("_ModelT", bound=BaseModel)


@dataclass(frozen=True)
class TranscriptTurnSpec:
    role: TurnRole
    content: str
    line: int


@dataclass(frozen=True)
class ProbeSpec:
    probe_id: str
    order: int
    concern_id: str
    topic: str
    category: str
    stress_scenario_id: str | None
    references: tuple[ArtifactRef, ...]
    status: ProbeStatus
    title: str
    turns: tuple[TranscriptTurnSpec, ...]
    line: int


@dataclass(frozen=True)
class FixtureDocument:
    source: Path
    problem_prompt: str
    functional_requirements: tuple[FunctionalRequirement, ...]
    non_functional_requirements: tuple[NonFunctionalRequirement, ...]
    assumptions: tuple[Assumption, ...]
    estimates: tuple[Estimate, ...]
    entities: tuple[Entity, ...]
    api_operations: tuple[ApiOperation, ...]
    data_flow: DataFlow | None
    clarifications: tuple[ClarificationExchange, ...]
    graph_document: GraphDocument
    probes: tuple[ProbeSpec, ...]

    @property
    def has_completed_deep_dive(self) -> bool:
        return any(probe.status is ProbeStatus.COMPLETED for probe in self.probes)

    @property
    def has_skipped_deep_dive(self) -> bool:
        return not self.probes or any(
            probe.status is ProbeStatus.SKIPPED for probe in self.probes
        )


def load_fixture_document(path: Path) -> FixtureDocument:
    issues: list[ValidationIssue] = []
    if not path.is_file():
        issues.append(
            ValidationIssue(
                code="fixture.missing_file",
                message=f"fixture file not found: {path}",
                path=path,
                hint=f"expected {FIXTURE_FILENAME} inside the fixture directory",
            )
        )
        raise CalibrationInputError(issues)
    document = MarkdownDocument(path, path.read_text(encoding="utf-8"), issues)
    parser = _FixtureParser(document, issues)
    fixture = parser.run()
    if issues or fixture is None:
        raise CalibrationInputError(issues)
    return fixture


class _FixtureParser:
    def __init__(self, document: MarkdownDocument, issues: list[ValidationIssue]) -> None:
        self.document = document
        self.path = document.path
        self.issues = issues

    def error(
        self,
        code: str,
        message: str,
        *,
        line: int | None = None,
        hint: str | None = None,
    ) -> None:
        self.issues.append(
            ValidationIssue(
                code=code, message=message, path=self.path, line=line, hint=hint
            )
        )

    def run(self) -> FixtureDocument | None:
        problem_prompt = self._problem_prompt()
        functional_requirements = self._functional_requirements()
        non_functional_requirements = self._non_functional_requirements()
        assumptions = self._assumptions()
        estimates = self._estimates()
        clarifications = self._clarifications()
        entities = self._entities()
        api_operations = self._api_operations()
        data_flow = self._data_flow()
        graph = self._graph()
        probes = self._probes()

        if self.issues:
            return None

        return FixtureDocument(
            source=self.path,
            problem_prompt=problem_prompt,
            functional_requirements=tuple(functional_requirements),
            non_functional_requirements=tuple(non_functional_requirements),
            assumptions=tuple(assumptions),
            estimates=tuple(estimates),
            entities=tuple(entities),
            api_operations=tuple(api_operations),
            data_flow=data_flow,
            clarifications=tuple(clarifications),
            graph_document=graph,
            probes=tuple(probes),
        )

    def _section(self, title: str, *, required: bool = True) -> Section | None:
        if required:
            return self.document.require_section(title)
        return self.document.section(title)

    def _table(
        self,
        section: Section,
        name: str,
        *,
        required: set[str],
        optional: set[str] | None = None,
        aliases: dict[str, str] | None = None,
        after_label: str | None = None,
    ) -> Table | None:
        return parse_table(
            self.document,
            section.body,
            table_name=name,
            required=required,
            optional=optional or set(),
            aliases=aliases,
            after_label=after_label,
        )

    def _model(
        self,
        model_type: type[_ModelT],
        data: dict[str, object],
        *,
        line: int,
        context: str,
        hint: str | None = None,
    ) -> _ModelT | None:
        try:
            return model_type.model_validate(data)
        except ValidationError as exc:
            for error in exc.errors():
                location = ".".join(str(part) for part in error["loc"])
                self.error(
                    "fixture.invalid_field",
                    f"{context}: {location}: {error['msg']}",
                    line=line,
                    hint=hint,
                )
            return None

    def _enum(
        self,
        enum_type: type[_EnumT],
        value: str,
        *,
        line: int,
        field_name: str,
        context: str,
    ) -> _EnumT | None:
        try:
            return enum_type(value)
        except ValueError:
            members = getattr(enum_type, "__members__", {})
            allowed = ", ".join(str(item) for item in members)
            self.error(
                "fixture.invalid_enum",
                f'{context}: unknown {field_name} "{value}"',
                line=line,
                hint=f"allowed values: {allowed}",
            )
            return None

    def _problem_prompt(self) -> str:
        section = self._section("Problem prompt")
        if section is None:
            return ""
        text = join_body(section)
        if not text:
            self.error(
                "fixture.empty_problem_prompt",
                "the Problem prompt section is empty",
                line=section.line,
                hint="write the one- or two-sentence public problem prompt",
            )
        return text

    def _functional_requirements(self) -> list[FunctionalRequirement]:
        section = self._section("Functional requirements")
        if section is None:
            return []
        table = self._table(
            section,
            "Functional requirements",
            required={"id", "priority", "text"},
            aliases={"requirement": "text"},
        )
        if table is None:
            return []
        return self._collect_ids(
            self._parse_functional_requirements(table),
            "functional requirement",
        )

    def _parse_functional_requirements(
        self, table: Table
    ) -> list[FunctionalRequirement]:
        items: list[FunctionalRequirement] = []
        for row in table.rows:
            identifier = table.cell(row, "id")
            priority = self._enum(
                Priority,
                table.cell(row, "priority"),
                line=row.line,
                field_name="priority",
                context=identifier or "requirement",
            )
            if not identifier or priority is None:
                continue
            item = self._model(
                FunctionalRequirement,
                {
                    "id": identifier,
                    "priority": priority,
                    "text": table.cell(row, "text"),
                },
                line=row.line,
                context=f"functional requirement {identifier}",
                hint="use the row format | FR1 | P0 | requirement text |",
            )
            if item is not None:
                items.append(item)
        return items

    def _non_functional_requirements(self) -> list[NonFunctionalRequirement]:
        section = self._section("Non-functional requirements")
        if section is None:
            return []
        table = self._table(
            section,
            "Non-functional requirements",
            required={"id", "text"},
            optional={"metric", "threshold", "unit", "scope"},
            aliases={"requirement": "text"},
        )
        if table is None:
            return []
        items: list[NonFunctionalRequirement] = []
        for row in table.rows:
            identifier = table.cell(row, "id")
            if not identifier:
                continue
            item = self._model(
                NonFunctionalRequirement,
                {
                    "id": identifier,
                    "text": table.cell(row, "text"),
                    "metric": _optional(table.cell(row, "metric")),
                    "threshold": _optional(table.cell(row, "threshold")),
                    "unit": _optional(table.cell(row, "unit")),
                    "scope": _optional(table.cell(row, "scope")),
                },
                line=row.line,
                context=f"NFR {identifier}",
                hint=(
                    "the structured target columns are optional; leave them blank "
                    "or write a value"
                ),
            )
            if item is not None:
                items.append(item)
        return self._collect_ids(items, "non-functional requirement")

    def _assumptions(self) -> list[Assumption]:
        section = self._section("Assumptions")
        if section is None:
            return []
        table = self._table(
            section,
            "Assumptions",
            required={"id", "text"},
            aliases={"assumption": "text"},
        )
        if table is None:
            return []
        items: list[Assumption] = []
        for row in table.rows:
            identifier = table.cell(row, "id")
            if not identifier:
                continue
            item = self._model(
                Assumption,
                {"id": identifier, "text": table.cell(row, "text")},
                line=row.line,
                context=f"assumption {identifier}",
            )
            if item is not None:
                items.append(item)
        return self._collect_ids(items, "assumption")

    def _estimates(self) -> list[Estimate]:
        section = self._section("Capacity estimates", required=False)
        if section is None:
            return []
        table = self._table(
            section,
            "Capacity estimates",
            required={"id", "text"},
            optional={"calculation", "implication"},
            aliases={"estimate": "text"},
        )
        if table is None:
            return []
        items: list[Estimate] = []
        for row in table.rows:
            identifier = table.cell(row, "id")
            if not identifier:
                continue
            item = self._model(
                Estimate,
                {
                    "id": identifier,
                    "text": table.cell(row, "text"),
                    "calculation": _optional(table.cell(row, "calculation")),
                    "implication": _optional(table.cell(row, "implication")),
                },
                line=row.line,
                context=f"estimate {identifier}",
            )
            if item is not None:
                items.append(item)
        return self._collect_ids(items, "estimate")

    def _clarifications(self) -> list[ClarificationExchange]:
        section = self._section("Clarifications", required=False)
        if section is None:
            return []
        table = self._table(
            section,
            "Clarifications",
            required={"id", "question", "answer"},
            optional={"supporting_fact_ids"},
            aliases={"supporting_facts": "supporting_fact_ids"},
        )
        if table is None:
            return []
        items: list[ClarificationExchange] = []
        for row in table.rows:
            identifier = table.cell(row, "id")
            if not identifier:
                continue
            fact_ids = [
                token
                for token in re.split(r"[,;\s]+", table.cell(row, "supporting_fact_ids"))
                if token
            ]
            item = self._model(
                ClarificationExchange,
                {
                    "id": identifier,
                    "question": table.cell(row, "question"),
                    "answer": table.cell(row, "answer"),
                    "supporting_fact_ids": fact_ids,
                },
                line=row.line,
                context=f"clarification {identifier}",
            )
            if item is not None:
                items.append(item)
        return self._collect_ids(items, "clarification")

    def _entities(self) -> list[Entity]:
        section = self._section("Entities")
        if section is None:
            return []
        drafts = _EntityDraft.collect(self, section)
        entities: list[Entity] = []
        for draft in drafts:
            item = self._model(
                Entity,
                draft.to_data(),
                line=draft.line,
                context=f"entity {draft.name}",
                hint=(
                    "use '**name**' then bullets like '- field (type, constraint)' "
                    "or '- key: (field_a, field_b)'"
                ),
            )
            if item is not None:
                entities.append(item)
        if not entities and not self.issues:
            self.error(
                "fixture.empty_entities",
                "the Entities section declares no entities",
                line=section.line,
                hint="add at least one '**entity**' block",
            )
        return self._collect_ids(entities, "entity")

    def _api_operations(self) -> list[ApiOperation]:
        section = self._section("API operations")
        if section is None:
            return []
        operations = _ApiOperationDraft.collect(self, section)
        items: list[ApiOperation] = []
        for operation in operations:
            raw_interface = operation.bullets.get(
                "interface_type", ("rest", operation.line)
            )[0]
            if (
                self._enum(
                    ApiInterfaceType,
                    raw_interface,
                    line=operation.line,
                    field_name="interface_type",
                    context=operation.identifier,
                )
                is None
            ):
                continue
            item = self._model(
                ApiOperation,
                operation.to_data(),
                line=operation.line,
                context=f"API operation {operation.identifier}",
                hint=(
                    "use '**METHOD /path** — purpose' then bullets like "
                    "'- supports: FR1' or '- response: `...`'"
                ),
            )
            if item is not None:
                items.append(item)
        if not items and not self.issues:
            self.error(
                "fixture.empty_api_operations",
                "the API operations section declares no operations",
                line=section.line,
                hint="add at least one '**GET /path** — purpose' block",
            )
        return self._collect_ids(items, "API operation")

    def _data_flow(self) -> DataFlow | None:
        section = self._section("Data flow", required=False)
        if section is None:
            return None
        table = self._table(
            section,
            "Data flow",
            required={"id", "description"},
            aliases={"step_id": "id"},
        )
        if table is None:
            return None
        steps: list[DataFlowStep] = []
        for row in table.rows:
            identifier = table.cell(row, "id")
            if not identifier:
                continue
            step = self._model(
                DataFlowStep,
                {"id": identifier, "description": table.cell(row, "description")},
                line=row.line,
                context=f"data flow step {identifier}",
            )
            if step is not None:
                steps.append(step)
        return DataFlow(steps=self._collect_ids(steps, "data flow step"))

    def _graph(self) -> GraphDocument:
        section = self._section("Phase 3 - Architecture")
        if section is None:
            return GraphDocument(nodes=[], edges=[])
        node_table = self._table(
            section,
            "Nodes",
            required={"id", "role", "label"},
            optional={
                "custom_role_name",
                "technology",
                "subtitle",
                "icon_key",
                "annotations",
            },
            aliases={"node_id": "id"},
            after_label="Nodes:",
        )
        edge_table = self._table(
            section,
            "Edges",
            required={"id"},
            optional={
                "source",
                "target",
                "source_target",
                "label",
                "protocol",
                "custom_protocol_name",
                "interaction_pattern",
                "custom_interaction_name",
                "purpose",
                "annotations",
            },
            after_label="Edges:",
        )
        nodes = self._parse_nodes(node_table) if node_table is not None else []
        edges = self._parse_edges(edge_table) if edge_table is not None else []
        if not nodes and not self.issues:
            self.error(
                "fixture.empty_graph",
                "the architecture declares no nodes",
                line=section.line,
                hint="add rows under the 'Nodes:' table",
            )
        if not edges and not self.issues:
            self.error(
                "fixture.empty_graph",
                "the architecture declares no edges",
                line=section.line,
                hint="add rows under the 'Edges:' table",
            )
        nodes = self._collect_ids(nodes, "graph node")
        edges = self._collect_ids(edges, "graph edge")
        return GraphDocument(nodes=nodes, edges=edges)

    def _parse_nodes(self, table: Table) -> list[GraphNode]:
        nodes: list[GraphNode] = []
        for row in table.rows:
            identifier = table.cell(row, "id")
            raw_role = table.cell(row, "role")
            role = self._enum(
                NodeRole,
                raw_role,
                line=row.line,
                field_name="role",
                context=identifier or "node",
            )
            if not identifier or role is None:
                continue
            node = self._model(
                GraphNode,
                {
                    "id": identifier,
                    "role": role,
                    "custom_role_name": _optional(table.cell(row, "custom_role_name")),
                    "label": table.cell(row, "label"),
                    "technology": _optional(table.cell(row, "technology")),
                    "subtitle": _optional(table.cell(row, "subtitle")),
                    "icon_key": _optional(table.cell(row, "icon_key")),
                    "annotations": _split_annotations(table.cell(row, "annotations")),
                },
                line=row.line,
                context=f"node {identifier}",
            )
            if node is not None:
                nodes.append(node)
        return nodes

    def _parse_edges(self, table: Table) -> list[GraphEdge]:
        edges: list[GraphEdge] = []
        for row in table.rows:
            identifier = table.cell(row, "id")
            source, target = _edge_endpoints(table, row)
            raw_protocol = table.cell(row, "protocol")
            protocol = None
            if not is_blank_marker(raw_protocol):
                kind = self._enum(
                    ProtocolKind,
                    raw_protocol,
                    line=row.line,
                    field_name="protocol",
                    context=identifier or "edge",
                )
                if kind is None:
                    continue
                protocol = self._model(
                    EdgeProtocol,
                    {
                        "kind": kind,
                        "custom_name": _optional(
                            table.cell(row, "custom_protocol_name")
                        ),
                    },
                    line=row.line,
                    context=f"edge {identifier} protocol",
                )
                if protocol is None:
                    continue
            raw_pattern = table.cell(row, "interaction_pattern")
            pattern = (
                InteractionPattern.UNSPECIFIED
                if is_blank_marker(raw_pattern)
                else self._enum(
                    InteractionPattern,
                    raw_pattern,
                    line=row.line,
                    field_name="interaction_pattern",
                    context=identifier or "edge",
                )
            )
            if pattern is None or not identifier:
                continue
            edge = self._model(
                GraphEdge,
                {
                    "id": identifier,
                    "source_node_id": source,
                    "target_node_id": target,
                    "label": _optional(table.cell(row, "label")),
                    "protocol": protocol,
                    "interaction_pattern": pattern,
                    "custom_interaction_name": _optional(
                        table.cell(row, "custom_interaction_name")
                    ),
                    "purpose": _optional(table.cell(row, "purpose")),
                    "annotations": _split_annotations(table.cell(row, "annotations")),
                },
                line=row.line,
                context=f"edge {identifier}",
                hint=(
                    "use either '| id | source -> target | ... |' or separate "
                    "source and target columns"
                ),
            )
            if edge is not None:
                edges.append(edge)
        return edges

    def _probes(self) -> list[ProbeSpec]:
        section = self._section("Deep Dive transcript", required=False)
        if section is None:
            return []

        blocks = _probe_blocks(section)
        if not blocks:
            self.error(
                "fixture.empty_deep_dive",
                "the Deep Dive transcript section declares no probes",
                line=section.line,
                hint=(
                    "remove the section to represent skipped Deep Dives, or add "
                    "'### Probe 1 — title' blocks"
                ),
            )
            return []

        probes: list[ProbeSpec] = []
        expected_order = 1
        for block in blocks:
            probe = self._parse_probe(block)
            if probe is None:
                continue
            if probe.order != expected_order:
                self.error(
                    "fixture.probe_order",
                    f"probe order {probe.order} is out of sequence; expected {expected_order}",
                    line=probe.line,
                    hint="number probes 1, 2, 3, ... in document order",
                )
            expected_order = probe.order + 1
            probes.append(probe)
        return probes

    def _parse_probe(self, block: _ProbeBlock) -> ProbeSpec | None:
        metadata: dict[str, tuple[str, int]] = {}
        allowed = {
            "concern_id",
            "topic",
            "category",
            "stress_scenario_id",
            "references",
            "status",
        }
        for line in block.metadata:
            key, separator, value = line.text.strip()[1:].partition(":")
            key = key.strip()
            if not separator:
                self.error(
                    "fixture.probe_metadata",
                    f'probe metadata line "{line.text.strip()}" is missing a colon',
                    line=line.number,
                    hint=f"allowed fields: {', '.join(sorted(allowed))}",
                )
                continue
            if key not in allowed:
                self.error(
                    "fixture.probe_unknown_field",
                    f'probe metadata has unknown field "{key}"',
                    line=line.number,
                    hint=f"allowed fields: {', '.join(sorted(allowed))}",
                )
                continue
            metadata[key] = (value.strip(), line.number)

        for required in ("concern_id", "topic", "category", "status"):
            if required not in metadata:
                self.error(
                    "fixture.probe_missing_field",
                    f'probe metadata is missing required field "{required}"',
                    line=block.line,
                    hint=f"allowed fields: {', '.join(sorted(allowed))}",
                )
        if any(
            required not in metadata
            for required in ("concern_id", "topic", "category", "status")
        ):
            return None

        status = self._enum(
            ProbeStatus,
            metadata["status"][0],
            line=metadata["status"][1],
            field_name="probe status",
            context=block.title,
        )
        if status is None:
            return None

        references: list[ArtifactRef] = []
        if "references" in metadata:
            references = parse_artifact_refs(
                metadata["references"][0],
                path=self.path,
                line=metadata["references"][1],
                issues=self.issues,
                context=block.title,
            )
        if self._validate_probe_turns(block, status) is False:
            return None

        return ProbeSpec(
            probe_id=f"probe_{block.order}",
            order=block.order,
            concern_id=metadata["concern_id"][0],
            topic=metadata["topic"][0],
            category=metadata["category"][0],
            stress_scenario_id=_optional(
                metadata.get("stress_scenario_id", ("", block.line))[0]
            ),
            references=tuple(references),
            status=status,
            title=block.title,
            turns=tuple(block.turns),
            line=block.line,
        )

    def _validate_probe_turns(self, block: _ProbeBlock, status: ProbeStatus) -> bool | None:
        if not block.turns:
            self.error(
                "fixture.probe_no_turns",
                f"probe {block.order} has no conversation turns",
                line=block.line,
                hint=(
                    "include at least the '> **INTERVIEWER:** ...' question; "
                    "omit the whole section to represent skipped Deep Dives"
                ),
            )
            return False
        interviewer = [turn for turn in block.turns if turn.role is TurnRole.INTERVIEWER]
        candidate = [turn for turn in block.turns if turn.role is TurnRole.CANDIDATE]
        if not interviewer:
            self.error(
                "fixture.probe_no_question",
                f"probe {block.order} has no INTERVIEWER turn",
                line=block.line,
                hint="start the transcript with '> **INTERVIEWER:** ...'",
            )
            return False
        if status is ProbeStatus.COMPLETED and not candidate:
            self.error(
                "fixture.probe_no_answer",
                f"completed probe {block.order} has no CANDIDATE turn",
                line=block.line,
                hint="add '> **CANDIDATE:** ...' or mark the probe skipped",
            )
            return False
        if status is ProbeStatus.SKIPPED and candidate:
            self.error(
                "fixture.probe_skipped_with_answer",
                f"skipped probe {block.order} contains a CANDIDATE turn",
                line=block.line,
                hint="remove the candidate turn or change the status",
            )
            return False
        return True

    def _collect_ids(self, items: list[_ModelT], label: str) -> list[_ModelT]:
        seen: set[str] = set()
        collected: list[_ModelT] = []
        for item in items:
            identifier = getattr(item, "id", None)
            if not isinstance(identifier, str):
                collected.append(item)
                continue
            if identifier in seen:
                self.error(
                    "fixture.duplicate_id",
                    f'duplicate {label} id "{identifier}"',
                    hint="every artifact needs a unique id",
                )
                continue
            seen.add(identifier)
            collected.append(item)
        return collected


@dataclass
class _EntityDraft:
    name: str
    identifier: str
    line: int
    purpose: str | None = None
    fields: list[EntityField] = field(default_factory=list)
    keys: list[str] = field(default_factory=list)
    relationships: list[EntityRelationship] = field(default_factory=list)
    lifecycle_notes: str | None = None

    @classmethod
    def collect(cls, parser: _FixtureParser, section: Section) -> list[_EntityDraft]:
        drafts: list[_EntityDraft] = []
        current: _EntityDraft | None = None
        for line in section.body:
            stripped = line.text.strip()
            if not stripped:
                continue
            bold = re.fullmatch(r"\*\*(.+?)\*\*", stripped)
            if bold is not None:
                name = bold.group(1).strip()
                current = cls(
                    name=name,
                    identifier=_slug(name),
                    line=line.number,
                )
                drafts.append(current)
                continue
            if not stripped.startswith("- "):
                parser.error(
                    "fixture.unexpected_entity_text",
                    f'unexpected text in Entities: "{stripped}"',
                    line=line.number,
                    hint=(
                        "use '**name**' entity headings and '- field (type, ...)' "
                        "or '- key: (...)' bullets"
                    ),
                )
                continue
            if current is None:
                parser.error(
                    "fixture.field_outside_entity",
                    "entity field appears before any '**name**' heading",
                    line=line.number,
                    hint="start the entity with a bold name line",
                )
                continue
            current.add_bullet(parser, line, stripped[2:].strip())
        return drafts

    def add_bullet(self, parser: _FixtureParser, line: Line, body: str) -> None:
        identifier = re.fullmatch(r"id:\s*(.+)", body)
        if identifier is not None:
            self.identifier = identifier.group(1).strip()
            return
        key = re.fullmatch(r"key:\s*\((.*)\)", body)
        if key is not None:
            self.keys.extend(
                part.strip() for part in key.group(1).split(",") if part.strip()
            )
            return
        purpose = re.fullmatch(r"purpose:\s*(.+)", body)
        if purpose is not None:
            self.purpose = purpose.group(1).strip()
            return
        lifecycle = re.fullmatch(r"lifecycle(?:_notes)?:\s*(.+)", body)
        if lifecycle is not None:
            self.lifecycle_notes = lifecycle.group(1).strip()
            return
        relationship = re.fullmatch(r"relationship:\s*(\S+)\s*,\s*(.+)", body)
        if relationship is not None:
            target = relationship.group(1).strip()
            remainder = relationship.group(2).strip()
            cardinality, _, description = remainder.partition(",")
            try:
                relationship_item = EntityRelationship(
                    target_entity_id=target,
                    cardinality=cardinality.strip(),
                    description=description.strip() or None,
                )
            except ValidationError as exc:
                parser.error(
                    "fixture.invalid_relationship",
                    f'invalid entity relationship "- {body}": {exc.errors()[0]["msg"]}',
                    line=line.number,
                    hint="use '- relationship: target_entity_id, cardinality, description'",
                )
                return
            self.relationships.append(relationship_item)
            return
        parsed = re.fullmatch(r"(.+?)\s*\((.+)\)", body)
        if parsed is None:
            parser.error(
                "fixture.unexpected_entity_bullet",
                f'unrecognized entity bullet "- {body}"',
                line=line.number,
                hint=(
                    "use '- field (type, constraint)', '- key: (a, b)', "
                    "'- purpose: ...', '- relationship: target, cardinality, description', "
                    "or '- lifecycle: ...'"
                ),
            )
            return
        parts = [part.strip() for part in parsed.group(2).split(",")]
        try:
            entity_field = EntityField(
                name=parsed.group(1).strip(),
                type=parts[0],
                nullable="nullable" in parts[1:],
                constraints=[part for part in parts[1:] if part != "nullable"],
            )
        except ValidationError as exc:
            parser.error(
                "fixture.invalid_entity_field",
                f'invalid entity field "- {body}": {exc.errors()[0]["msg"]}',
                line=line.number,
                hint="use '- field (type, constraint)' with a non-empty name and type",
            )
            return
        self.fields.append(entity_field)

    def to_data(self) -> dict[str, object]:
        return {
            "id": self.identifier,
            "name": self.name,
            "purpose": self.purpose,
            "fields": self.fields,
            "keys": self.keys,
            "relationships": self.relationships,
            "lifecycle_notes": self.lifecycle_notes,
        }


@dataclass
class _ApiOperationDraft:
    method: str | None
    path_or_name: str
    purpose: str
    line: int
    bullets: dict[str, tuple[str, int]] = field(default_factory=dict)

    @property
    def identifier(self) -> str:
        explicit = self.bullets.get("id")
        if explicit is not None and explicit[0]:
            return explicit[0]
        method = (self.method or "op").lower()
        return f"api_{method}_{_path_slug(self.path_or_name)}"

    @classmethod
    def collect(
        cls, parser: _FixtureParser, section: Section
    ) -> list[_ApiOperationDraft]:
        drafts: list[_ApiOperationDraft] = []
        current: _ApiOperationDraft | None = None
        allowed = {
            "id",
            "request",
            "response",
            "auth",
            "idempotency",
            "error_semantics",
            "consistency",
            "pagination",
            "ordering",
            "supports",
            "interface_type",
            "custom_interface_type",
            "method",
            "path_or_name",
        }
        header = re.compile(r"^\*\*(.+?)\*\*\s*[\u2014\u2013-]\s*(.+)$")
        for line in section.body:
            stripped = line.text.strip()
            if not stripped:
                continue
            match = header.fullmatch(stripped)
            if match is not None:
                signature = match.group(1).strip()
                parts = signature.split(None, 1)
                if len(parts) == 2 and parts[0].isalpha() and parts[0].isupper():
                    method, path_or_name = parts[0], parts[1].strip()
                else:
                    method, path_or_name = None, signature
                current = cls(
                    method=method,
                    path_or_name=path_or_name,
                    purpose=match.group(2).strip(),
                    line=line.number,
                )
                drafts.append(current)
                continue
            if not stripped.startswith("- "):
                parser.error(
                    "fixture.unexpected_api_text",
                    f'unexpected text in API operations: "{stripped}"',
                    line=line.number,
                    hint="use '**METHOD /path** — purpose' headings and '- key: value' bullets",
                )
                continue
            if current is None:
                parser.error(
                    "fixture.api_bullet_outside_operation",
                    "API bullet appears before any operation heading",
                    line=line.number,
                    hint="start each operation with '**METHOD /path** — purpose'",
                )
                continue
            key, separator, value = stripped[2:].partition(":")
            key = key.strip()
            if not separator:
                parser.error(
                    "fixture.api_bullet_format",
                    f'API bullet "{stripped}" is missing a colon',
                    line=line.number,
                    hint=f"allowed fields: {', '.join(sorted(allowed))}",
                )
                continue
            if key not in allowed:
                parser.error(
                    "fixture.api_unknown_field",
                    f'API operation has unknown field "{key}"',
                    line=line.number,
                    hint=f"allowed fields: {', '.join(sorted(allowed))}",
                )
                continue
            current.bullets[key] = (_strip_code(value.strip()), line.number)
        return drafts

    def to_data(self) -> dict[str, object]:
        raw_interface = self.bullets.get("interface_type", ("rest", self.line))[0]
        try:
            interface_type = ApiInterfaceType(raw_interface)
        except ValueError:
            interface_type = ApiInterfaceType.REST
        method = self.bullets.get("method", (self.method or "", self.line))[0] or None
        path_or_name = self.bullets.get("path_or_name", (self.path_or_name, self.line))[0]
        supports: list[str] | None = None
        if "supports" in self.bullets:
            supports = [
                token
                for token in re.split(r"[,;\s]+", self.bullets["supports"][0])
                if token
            ]
        return {
            "id": self.identifier,
            "interface_type": interface_type,
            "custom_interface_type": _optional(
                self.bullets.get("custom_interface_type", ("", self.line))[0]
            ),
            "method": method,
            "path_or_name": path_or_name,
            "purpose": self.purpose,
            "supports_requirement_ids": supports,
            "request": _optional(self.bullets.get("request", ("", self.line))[0]),
            "response": _optional(self.bullets.get("response", ("", self.line))[0]),
            "auth": _optional(self.bullets.get("auth", ("", self.line))[0]),
            "idempotency": _optional(
                self.bullets.get("idempotency", ("", self.line))[0]
            ),
            "error_semantics": _optional(
                self.bullets.get("error_semantics", ("", self.line))[0]
            ),
            "consistency": _optional(
                self.bullets.get("consistency", ("", self.line))[0]
            ),
            "pagination": _optional(self.bullets.get("pagination", ("", self.line))[0]),
            "ordering": _optional(self.bullets.get("ordering", ("", self.line))[0]),
        }


@dataclass(frozen=True)
class _ProbeBlock:
    order: int
    title: str
    line: int
    metadata: list[Line]
    turns: list[TranscriptTurnSpec]


def _probe_blocks(section: Section) -> list[_ProbeBlock]:
    heading = re.compile(r"^#{1,6}\s+Probe\s+(\d+)(?:\s*[\u2014\u2013-]\s*(.+))?$")
    blocks: list[_ProbeBlock] = []
    current_order: int | None = None
    current_title = ""
    current_line = 0
    metadata: list[Line] = []
    turns: list[TranscriptTurnSpec] = []
    current_role: TurnRole | None = None
    current_content: list[str] = []
    current_turn_line = 0

    def flush_turn() -> None:
        nonlocal current_role, current_content, current_turn_line
        if current_role is not None:
            text = "\n".join(current_content).strip()
            if text:
                turns.append(
                    TranscriptTurnSpec(
                        role=current_role, content=text, line=current_turn_line
                    )
                )
        current_role = None
        current_content = []
        current_turn_line = 0

    def flush_block() -> None:
        nonlocal current_order
        flush_turn()
        if current_order is not None:
            blocks.append(
                _ProbeBlock(
                    order=current_order,
                    title=current_title,
                    line=current_line,
                    metadata=metadata.copy(),
                    turns=turns.copy(),
                )
            )
        metadata.clear()
        turns.clear()

    for line in section.body:
        stripped = line.text.strip()
        match = heading.match(stripped)
        if match is not None:
            flush_block()
            current_order = int(match.group(1))
            current_title = (match.group(2) or f"Probe {current_order}").strip()
            current_line = line.number
            continue
        if current_order is None:
            if stripped:
                # Text before the first probe heading is not part of any probe.
                metadata.append(line)
            continue
        if stripped.startswith(">"):
            body = stripped[1:].lstrip()
            if not body:
                if current_role is not None:
                    current_content.append("")
                continue
            for role, marker in (
                (TurnRole.INTERVIEWER, "**INTERVIEWER:**"),
                (TurnRole.CANDIDATE, "**CANDIDATE:**"),
            ):
                if body.startswith(marker):
                    flush_turn()
                    current_role = role
                    current_turn_line = line.number
                    current_content = [body[len(marker) :].strip()]
                    break
            else:
                if current_role is None:
                    current_content = [body]
                    current_role = TurnRole.INTERVIEWER
                    current_turn_line = line.number
                else:
                    current_content.append(body)
            continue
        if stripped.startswith("- "):
            metadata.append(line)
            continue
        if stripped:
            # A heading not matching "Probe n" ends the transcript body.
            metadata.append(line)
    flush_block()
    return blocks


def _edge_endpoints(table: Table, row: TableRow) -> tuple[str, str]:
    combined = table.cell(row, "source_target") if "source_target" in table.columns else ""
    if combined:
        for separator in ("\u2192", "->"):
            if separator in combined:
                source, _, target = combined.partition(separator)
                return source.strip(), target.strip()
    return table.cell(row, "source"), table.cell(row, "target")


def _split_annotations(value: str) -> list[str]:
    if is_blank_marker(value):
        return []
    return [part.strip() for part in value.split(";") if part.strip()]


def _optional(value: str) -> str | None:
    return None if is_blank_marker(value) else value.strip()


def _strip_code(value: str) -> str:
    stripped = value.strip()
    if len(stripped) >= 2 and stripped.startswith("`") and stripped.endswith("`"):
        return stripped[1:-1]
    return stripped


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def _path_slug(path: str) -> str:
    without_params = re.sub(r"[{}]", "", path)
    parts = [part for part in re.split(r"[/_]+", without_params) if part]
    return "_".join(parts) or "root"
