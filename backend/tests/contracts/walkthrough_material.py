"""Read ``docs/walkthrough/walkthrough.md`` as the read-as-written fixture.

The walkthrough is the source of truth for the Mocked probes, the candidate
answer, the mocked scorecard evidence, and the expected static findings. Parsing
it (rather than copying its text into the tests) means a change to the
walkthrough changes what the continuous checks assert.

The parser returns raw citations. Resolving a citation to a frozen ``ArtifactRef``
needs the ``DesignContextProjection`` of ``example.md`` plus the parsed candidate
answer, so resolution happens in the test after the revision is built.

The baseline and stress scenario are read from the shipped URL Shortener problem
profile so the fixture cannot drift from the profile the application serves. The
expected-considerations list is the walkthrough's own echo fixture for the tier-2
overlap rule, independent of the profile's short-phrase considerations.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from example_material import ExampleMaterial
from support import (
    FIXED_TIME,
    build_projection,
    probe_versions,
    version_refs,
)

from groundwork.catalog import get_problem
from groundwork.contracts import (
    ArtifactRef,
    ArtifactType,
    DeepDiveProbe,
    DeepDiveTurn,
    DesignContextProjection,
    Evidence,
    EvidenceCheck,
    ProbeContextSnapshot,
    ProbeStatus,
    RevisionSnapshot,
    SnapshotArtifacts,
    TurnOperation,
    TurnRole,
    check_evidence,
    design_context_fingerprint,
)
from groundwork.deep_dives.validation import (
    ProbeValidationContext,
    Quantity,
    StressScenario,
    collect_allowed_quantities,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
WALKTHROUGH_PATH = REPO_ROOT / "docs" / "walkthrough" / "walkthrough.md"

#: Probe 2's 5,000 redirects/s and 100x both come from the shipped `SS_HOT_LINK`
#: scenario, which declares `F_POPULAR_LINK_RATE` as its baseline. Deriving them
#: here keeps the walkthrough fixture aligned with the profile.
_PROFILE = get_problem("url-shortener")
_POPULAR_LINK = next(fact for fact in _PROFILE.facts if fact.id == "F_POPULAR_LINK_RATE")
_HOT_LINK = next(
    scenario for scenario in _PROFILE.stress_scenarios if scenario.id == "SS_HOT_LINK"
)
assert _POPULAR_LINK.value is not None and _POPULAR_LINK.unit is not None
BASELINE_POPULAR_LINK = Quantity(float(_POPULAR_LINK.value), _POPULAR_LINK.unit)
STRESS_SCENARIO = StressScenario(
    scenario_id=_HOT_LINK.id,
    quantities=(
        Quantity(float(_HOT_LINK.stressed_value), _HOT_LINK.unit),
        Quantity(float(_HOT_LINK.stressed_value) / float(_POPULAR_LINK.value), "x"),
    ),
)
EXPECTED_CONSIDERATIONS = (
    "Cache misses for a hot key can create a thundering herd against the backing store.",
    "Request coalescing or single flight prevents concurrent misses for one key.",
    "Cache eviction under memory pressure changes the read path latency.",
)


@dataclass(frozen=True)
class WalkthroughProbe:
    order: int
    question: str
    concern_id: str | None
    stress_scenario_id: str | None
    references: tuple[str, ...]
    follow_up: str | None


@dataclass(frozen=True)
class EvidenceCitation:
    criterion_id: str
    status: str
    kind: str
    token: str
    field: str | None
    excerpt: str | None


@dataclass(frozen=True)
class StaticFindingExpectation:
    kind: str
    fact_text: str
    artifact_refs: tuple[str, ...]


@dataclass(frozen=True)
class Walkthrough:
    probes: dict[int, WalkthroughProbe]
    candidate_answers: dict[int, str]
    evidence: tuple[EvidenceCitation, ...]
    static_findings: tuple[StaticFindingExpectation, ...]


@dataclass(frozen=True)
class WalkthroughRevision:
    snapshot: RevisionSnapshot
    projection: DesignContextProjection


_KNOWN_FIELDS = frozenset(
    {
        "idempotency",
        "consistency",
        "request",
        "response",
        "auth",
        "error_semantics",
        "pagination",
        "ordering",
        "purpose",
        "label",
        "technology",
        "subtitle",
        "text",
        "metric",
        "threshold",
        "unit",
        "scope",
        "calculation",
        "implication",
        "name",
        "lifecycle_notes",
    }
)


def load_walkthrough(path: Path = WALKTHROUGH_PATH) -> Walkthrough:
    text = path.read_text(encoding="utf-8")
    blocks = _blocks(text)

    probe_questions: dict[int, str] = {}
    follow_ups: dict[int, str] = {}
    candidate_answers: dict[int, str] = {}
    stress_orders: set[int] = set()

    for block in blocks:
        heading = block.heading
        simple = re.fullmatch(r"Probe (\d+)", heading)
        stress = re.fullmatch(r"Probe (\d+) \(stress scenario\)", heading)
        follow_up = re.fullmatch(r"Probe (\d+), follow-up", heading)
        answer = re.fullmatch(r"Candidate answer to Probe (\d+)", heading)
        if simple is not None:
            probe_questions[int(simple.group(1))] = _blockquote(block.lines)
        elif stress is not None:
            order = int(stress.group(1))
            probe_questions[order] = _blockquote(block.lines)
            stress_orders.add(order)
        elif follow_up is not None:
            follow_ups[int(follow_up.group(1))] = _blockquote(block.lines)
        elif answer is not None:
            candidate_answers[int(answer.group(1))] = _blockquote(block.lines)

    concerns: dict[int, str] = {}
    for match in re.finditer(r"Probe (\d+) corresponds to concern `([^`]+)`", text):
        concerns[int(match.group(1))] = match.group(2)

    probes: dict[int, WalkthroughProbe] = {}
    for order, question in sorted(probe_questions.items()):
        probes[order] = WalkthroughProbe(
            order=order,
            question=question,
            concern_id=concerns.get(order),
            stress_scenario_id=STRESS_SCENARIO.scenario_id
            if order in stress_orders
            else None,
            references=tuple(re.findall(r"`([^`]+)`", question)),
            follow_up=follow_ups.get(order),
        )

    return Walkthrough(
        probes=probes,
        candidate_answers=candidate_answers,
        evidence=tuple(_parse_scorecard(blocks)),
        static_findings=tuple(_parse_static_findings(blocks)),
    )


def build_candidate_turns(walkthrough: Walkthrough) -> list[DeepDiveTurn]:
    return [
        DeepDiveTurn(
            turn_id=f"turn_probe_{order}_answer",
            probe_id=f"probe_{order}",
            session_id="session_1",
            sequence=2,
            role=TurnRole.CANDIDATE,
            content=answer,
            created_at=FIXED_TIME,
            operation=TurnOperation.CANDIDATE_RESPONSE,
        )
        for order, answer in sorted(walkthrough.candidate_answers.items())
    ]


def build_walkthrough_revision(
    material: ExampleMaterial, walkthrough: Walkthrough
) -> WalkthroughRevision:
    turns = build_candidate_turns(walkthrough)
    projection = build_projection(material, turns)
    probes = [
        _build_probe(walkthrough.probes[order], projection)
        for order in sorted(walkthrough.probes)
    ]
    snapshot = RevisionSnapshot(
        versions=version_refs(),
        artifacts=SnapshotArtifacts(
            functional_requirements=material.functional_requirements,
            non_functional_requirements=material.non_functional_requirements,
            assumptions=material.assumptions,
            estimates=material.estimates,
            entities=material.entities,
            api_operations=material.api_operations,
        ),
        graph_document=material.graph_document,
        graph_layout=material.graph_layout,
        deep_dive_probes=probes,
        deep_dive_turns=turns,
    )
    return WalkthroughRevision(snapshot=snapshot, projection=projection)


def validation_context(
    projection: DesignContextProjection,
    *,
    declared: tuple[Quantity, ...] = (BASELINE_POPULAR_LINK,),
    scenario: StressScenario | None = STRESS_SCENARIO,
) -> ProbeValidationContext:
    return ProbeValidationContext(
        projection=projection,
        allowed_quantities=collect_allowed_quantities(
            projection, declared=declared, scenario=scenario
        ),
        expected_considerations=EXPECTED_CONSIDERATIONS,
    )


def resolve_citation(
    projection: DesignContextProjection, citation: EvidenceCitation
) -> ArtifactRef:
    """Resolve one scorecard citation to a concrete artifact reference."""

    if citation.kind == "candidate_answer":
        candidate = next(
            turn
            for turn in projection.deep_dive_turns
            if turn.role is TurnRole.CANDIDATE
        )
        return ArtifactRef(
            artifact_type=ArtifactType.DEEP_DIVE_TURN,
            artifact_id=candidate.turn_id,
        )
    if citation.kind in {"graph_node", "graph_edge"}:
        artifact_type = (
            ArtifactType.GRAPH_NODE
            if citation.kind == "graph_node"
            else ArtifactType.GRAPH_EDGE
        )
        reference = ArtifactRef(
            artifact_type=artifact_type,
            artifact_id=citation.token,
            field=citation.field,
        )
        return _infer_field(projection, reference, citation.excerpt)

    reference = _resolve_token(projection, citation.token)
    if citation.field is not None:
        return reference.model_copy(update={"field": citation.field})
    return _infer_field(projection, reference, citation.excerpt)


def check_citation(
    projection: DesignContextProjection, citation: EvidenceCitation
) -> tuple[ArtifactRef, bool]:
    reference = resolve_citation(projection, citation)
    result = _check(projection, reference, citation.excerpt)
    return reference, result.ok


def _check(
    projection: DesignContextProjection, reference: ArtifactRef, excerpt: str | None
) -> EvidenceCheck:
    return check_evidence(
        projection, Evidence(reference=reference, excerpt=excerpt)
    )


def _build_probe(
    probe: WalkthroughProbe, projection: DesignContextProjection
) -> DeepDiveProbe:
    return DeepDiveProbe(
        probe_id=f"probe_{probe.order}",
        session_id="session_1",
        order=probe.order,
        concern_id=probe.concern_id or "hot_link_read_concentration",
        topic="Hot/viral short URLs",
        category="read_concentration",
        title=f"Probe {probe.order}",
        question_text=probe.question,
        references=[],
        stress_scenario_id=probe.stress_scenario_id,
        context_snapshot=ProbeContextSnapshot(
            design_context_schema_version=projection.schema_version,
            design_context=projection,
            fingerprint=design_context_fingerprint(projection),
        ),
        versions=probe_versions(),
        status=ProbeStatus.ACTIVE,
        follow_up_count=1 if probe.follow_up is not None else 0,
        created_at=FIXED_TIME,
        updated_at=FIXED_TIME,
    )


def _resolve_token(
    projection: DesignContextProjection, token: str
) -> ArtifactRef:
    families = (
        (ArtifactType.REQUIREMENT, projection.functional_requirements),
        (ArtifactType.NFR, projection.non_functional_requirements),
        (ArtifactType.ASSUMPTION, projection.assumptions),
        (ArtifactType.ESTIMATE, projection.estimates),
        (ArtifactType.ENTITY, projection.entities),
        (ArtifactType.API_OPERATION, projection.api_operations),
    )
    for artifact_type, items in families:
        if any(item.id == token for item in items):
            return ArtifactRef(artifact_type=artifact_type, artifact_id=token)

    for entity in projection.entities:
        if entity.name == token:
            return ArtifactRef(
                artifact_type=ArtifactType.ENTITY, artifact_id=entity.id
            )

    method_and_path = re.fullmatch(r"([A-Z]+)\s+(\S+)", token)
    if method_and_path is not None:
        method, path = method_and_path.groups()
        for operation in projection.api_operations:
            if operation.method == method and operation.path_or_name == path:
                return ArtifactRef(
                    artifact_type=ArtifactType.API_OPERATION,
                    artifact_id=operation.id,
                )

    for operation in projection.api_operations:
        if operation.path_or_name == token:
            return ArtifactRef(
                artifact_type=ArtifactType.API_OPERATION, artifact_id=operation.id
            )

    raise AssertionError(f"walkthrough citation does not resolve: {token!r}")


def _infer_field(
    projection: DesignContextProjection,
    reference: ArtifactRef,
    excerpt: str | None,
) -> ArtifactRef:
    if excerpt is None:
        return reference
    direct = _check(projection, reference, excerpt)
    if direct.ok:
        return reference
    for field in _candidate_fields(projection, reference):
        candidate = reference.model_copy(update={"field": field})
        if _check(projection, candidate, excerpt).ok:
            return candidate
    raise AssertionError(
        f"excerpt does not resolve for {reference.artifact_type} "
        f"{reference.artifact_id!r}: {excerpt!r}"
    )


def _candidate_fields(
    projection: DesignContextProjection, reference: ArtifactRef
) -> list[str]:
    match reference.artifact_type:
        case ArtifactType.REQUIREMENT | ArtifactType.ASSUMPTION:
            return ["text"]
        case ArtifactType.NFR:
            return ["text", "metric", "threshold", "unit", "scope"]
        case ArtifactType.ESTIMATE:
            return ["text", "calculation", "implication"]
        case ArtifactType.ENTITY:
            entity = next(
                (item for item in projection.entities if item.id == reference.artifact_id),
                None,
            )
            if entity is None:
                return []
            return [
                "purpose",
                "name",
                "lifecycle_notes",
                *(f"fields[{index}]" for index in range(len(entity.fields))),
            ]
        case ArtifactType.API_OPERATION:
            return [
                "path_or_name",
                "purpose",
                "request",
                "response",
                "auth",
                "idempotency",
                "error_semantics",
                "consistency",
                "pagination",
                "ordering",
            ]
        case ArtifactType.GRAPH_NODE:
            node = next(
                (
                    item
                    for item in projection.graph.nodes
                    if item.id == reference.artifact_id
                ),
                None,
            )
            if node is None:
                return []
            return [
                "label",
                "technology",
                "subtitle",
                *(f"annotations[{index}]" for index in range(len(node.annotations))),
            ]
        case ArtifactType.GRAPH_EDGE:
            edge = next(
                (
                    item
                    for item in projection.graph.edges
                    if item.id == reference.artifact_id
                ),
                None,
            )
            if edge is None:
                return []
            return [
                "label",
                "purpose",
                "protocol",
                *(f"annotations[{index}]" for index in range(len(edge.annotations))),
            ]
        case ArtifactType.DEEP_DIVE_TURN:
            return ["content"]
        case ArtifactType.CLARIFICATION:
            return ["question"]
        case _:
            return []


def _parse_scorecard(blocks: list[_Block]) -> list[EvidenceCitation]:
    citations: list[EvidenceCitation] = []
    for block in blocks:
        rows = _table(block.lines)
        if not rows or rows[0][0].strip().lower() != "criterion":
            continue
        for cells in rows[1:]:
            if len(cells) < 3:
                continue
            criterion = cells[0].strip().strip("`")
            status = cells[1].strip()
            citations.extend(_parse_evidence_cell(criterion, status, cells[2]))
    return citations


def _parse_evidence_cell(
    criterion: str, status: str, cell: str
) -> list[EvidenceCitation]:
    citations: list[EvidenceCitation] = []
    previous: tuple[str, str] | None = None
    for fragment in _split_outside_quotes(cell):
        text = fragment.strip()
        if not text:
            continue
        tokens = re.findall(r"`([^`]+)`", text)
        excerpt = _first_quote(text)
        lowered = text.lower()
        if lowered.startswith("candidate answer"):
            citations.append(
                EvidenceCitation(criterion, status, "candidate_answer", "", None, excerpt)
            )
            previous = None
            continue
        if lowered.startswith("edge "):
            token = tokens[0] if tokens else ""
            citations.append(
                EvidenceCitation(criterion, status, "graph_edge", token, None, excerpt)
            )
            previous = ("graph_edge", token)
            continue
        if lowered.startswith("node "):
            token = tokens[0] if tokens else ""
            citations.append(
                EvidenceCitation(
                    criterion, status, "graph_node", token, _field_after_token(text), excerpt
                )
            )
            previous = ("graph_node", token)
            continue

        if tokens and tokens[0] in _KNOWN_FIELDS and previous is not None:
            previous_kind, previous_token = previous
            citations.append(
                EvidenceCitation(
                    criterion, status, previous_kind, previous_token, tokens[0], excerpt
                )
            )
            continue
        if not tokens:
            continue

        token = tokens[0]
        field = tokens[1] if len(tokens) > 1 and tokens[1] in _KNOWN_FIELDS else None
        if field is None:
            field = _field_after_token(text)
        citations.append(
            EvidenceCitation(criterion, status, "auto", token, field, excerpt)
        )
        previous = ("auto", token)
    return citations


def _parse_static_findings(blocks: list[_Block]) -> list[StaticFindingExpectation]:
    expectations: list[StaticFindingExpectation] = []
    for block in blocks:
        if not block.heading.lower().startswith("static findings"):
            continue
        rows = _table(block.lines)
        if not rows or rows[0][0].strip().lower() != "kind":
            continue
        for cells in rows[1:]:
            if len(cells) < 3:
                continue
            kind = cells[0].strip().strip("`")
            fact_text = cells[1].strip()
            refs = tuple(part.strip() for part in cells[2].split(",") if part.strip())
            expectations.append(
                StaticFindingExpectation(
                    kind=kind, fact_text=fact_text, artifact_refs=refs
                )
            )
    return expectations


@dataclass(frozen=True)
class _Block:
    heading: str
    lines: list[str]


def _blocks(text: str) -> list[_Block]:
    blocks: list[_Block] = []
    heading: str | None = None
    lines: list[str] = []
    for line in text.splitlines():
        match = re.match(r"^#{1,6}\s+(.*)$", line)
        if match is not None:
            if heading is not None:
                blocks.append(_Block(heading=heading, lines=lines))
            heading = match.group(1).strip()
            lines = []
        elif heading is not None:
            lines.append(line)
    if heading is not None:
        blocks.append(_Block(heading=heading, lines=lines))
    return blocks


def _blockquote(lines: list[str]) -> str:
    quote: list[str] = []
    started = False
    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith(">"):
            started = True
            quote.append(re.sub(r"^>\s?", "", stripped))
        elif started:
            break
    return " ".join(part.strip() for part in quote if part.strip()).strip()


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


def _split_outside_quotes(text: str) -> list[str]:
    parts: list[str] = []
    buffer: list[str] = []
    in_quote = False
    for char in text:
        if char == '"':
            in_quote = not in_quote
        if char == ";" and not in_quote:
            parts.append("".join(buffer))
            buffer = []
        else:
            buffer.append(char)
    parts.append("".join(buffer))
    return parts


def _first_quote(text: str) -> str | None:
    match = re.search(r'"([^"]*)"', text)
    return match.group(1) if match is not None else None


def _field_after_token(text: str) -> str | None:
    match = re.search(r"`[^`]+`\s+([a-z_]+)\s*:", text)
    return match.group(1) if match is not None else None
