"""Deterministic tier-1/tier-2 checks for candidate-facing interviewer text.

Spec §10.10 classifies checks on model output by what code can actually prove.
Tier 1 is structural (schema/enum validity and reference existence). Tier 2 is
lint: deterministic rules that are heuristic by nature. Every rule here is
identified by a stable rule id so rejections can be counted by rule without
logging content, and each rule is unit-tested with positive and negative
examples (§15). A rejection never rewrites the question: the caller may make one
constrained repair and then fails closed.

These checks are generic over a ``DesignContextProjection`` and a supplied
allowed-quantities set; nothing here is specific to the walkthrough material.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from groundwork.contracts import DesignContextProjection

RULE_SET_VERSION = "1"

#: Tier-2 lint rule ids. They are stable keys for the local rejection counters.
RULE_QUESTION_COUNT = "tier2.question_count"
RULE_VERDICT_VOCABULARY = "tier2.verdict_vocabulary"
RULE_UNSOURCED_QUANTITY = "tier2.unsourced_quantity"
RULE_EXPECTED_CONSIDERATION_OVERLAP = "tier2.expected_consideration_overlap"

#: Tier-1 structural rule id.
RULE_ARTIFACT_REFERENCE_EXISTS = "tier1.artifact_reference_exists"

#: The candidate-facing verdict vocabulary from spec §10.10 and §10.7.1. It is
#: the same list the ``StaticFinding`` validator rejects; a test keeps them
#: aligned so one cannot drift from the other.
VERDICT_VOCABULARY = (
    "pass",
    "fail",
    "partial",
    "score",
    "correct",
    "incorrect",
    "good",
    "bad",
)

_VERDICT_RE = re.compile(r"\b(" + "|".join(VERDICT_VOCABULARY) + r")\b", re.IGNORECASE)

#: A probe asks exactly one question. A "question" is read as one interrogative
#: sentence (a ``?``) or one imperative prompt phrase, whichever is greater;
#: walkthrough probes such as "Walk me through what happens." carry no ``?``
#: (see ``docs/contracts.md``).
_EXPECTED_QUESTION_COUNT = 1
_IMPERATIVE_PROMPT_RE = re.compile(
    r"\b(?:walk me through|explain|describe|show me|tell me|outline)\b",
    re.IGNORECASE,
)

#: Expected-consideration overlap is measured on normalized word 6-grams. Any
#: shared 6-gram with an expected consideration is a near-verbatim echo.
_OVERLAP_NGRAM_SIZE = 6
_WORD_RE = re.compile(r"[a-z0-9]+")

#: Closed, versioned list of quantity units and their canonical forms. Values
#: with a ``k``/``m``/``b`` multiplier are scaled before comparison, so
#: ``5k reads/s`` and ``5,000 reads/s`` compare equal.
_UNIT_FORMS: dict[str, str] = {
    "%": "%",
    "ms": "ms",
    "millisecond": "ms",
    "milliseconds": "ms",
    "s": "s",
    "sec": "s",
    "secs": "s",
    "second": "s",
    "seconds": "s",
    "min": "min",
    "mins": "min",
    "minute": "min",
    "minutes": "min",
    "h": "h",
    "hr": "h",
    "hrs": "h",
    "hour": "h",
    "hours": "h",
    "req/s": "req/s",
    "rps": "req/s",
    "request per second": "req/s",
    "requests per second": "req/s",
    "redirect/s": "redirects/s",
    "redirects/s": "redirects/s",
    "redirect per second": "redirects/s",
    "redirects per second": "redirects/s",
    "read/s": "reads/s",
    "reads/s": "reads/s",
    "read per second": "reads/s",
    "reads per second": "reads/s",
    "write/s": "writes/s",
    "writes/s": "writes/s",
    "write per second": "writes/s",
    "writes per second": "writes/s",
    "gb": "GB",
    "mb": "MB",
    "tb": "TB",
    "kb": "KB",
    "byte": "bytes",
    "bytes": "bytes",
    "character": "characters",
    "characters": "characters",
    "char": "characters",
    "chars": "characters",
    "percent": "%",
    "per cent": "%",
    "percentage": "%",
    "redirect/day": "redirects/day",
    "redirects/day": "redirects/day",
    "redirect per day": "redirects/day",
    "redirects per day": "redirects/day",
    "link/day": "links/day",
    "links/day": "links/day",
    "link per day": "links/day",
    "links per day": "links/day",
    "click_event/s": "click_events/s",
    "click_events/s": "click_events/s",
    "click event per second": "click_events/s",
    "click events per second": "click_events/s",
    "click_event/day": "click_events/day",
    "click_events/day": "click_events/day",
    "click event per day": "click_events/day",
    "click events per day": "click_events/day",
    "x": "x",
    "\u00d7": "x",
}

_SCALE = {"k": 1_000.0, "m": 1_000_000.0, "b": 1_000_000_000.0}

#: Time units normalize to seconds so ``500ms``, ``500 ms``, and ``0.5 s``
#: compare equal (spec §10.10).
_TIME_TO_SECONDS: dict[str, tuple[str, float]] = {
    "ms": ("s", 0.001),
    "s": ("s", 1.0),
    "min": ("s", 60.0),
    "h": ("s", 3_600.0),
}

_UNIT_RE = "|".join(
    sorted((re.escape(form) for form in _UNIT_FORMS), key=len, reverse=True)
)
_QUANTITY_RE = re.compile(
    rf"(?<![\w.])(?P<number>\d[\d,]*(?:\.\d+)?)(?:(?P<scale>[kKmMbB])(?=\s|$))?\s*"
    rf"(?P<unit>{_UNIT_RE})(?!\w)",
    re.IGNORECASE,
)


@dataclass(frozen=True, order=True)
class Quantity:
    """A number with a canonical unit, comparable across equivalent forms."""

    value: float
    unit: str


@dataclass(frozen=True)
class StressScenario:
    """A declared stress scenario: its own quantities are allowed sources.

    The scenario is supplied by the problem profile in production. The
    walkthrough harness supplies a stand-in until the catalog is authored (see
    ``docs/contracts.md``).
    """

    scenario_id: str
    quantities: tuple[Quantity, ...]


@dataclass(frozen=True)
class ProbeValidationContext:
    projection: DesignContextProjection
    allowed_quantities: tuple[Quantity, ...] = ()
    expected_considerations: tuple[str, ...] = ()


@dataclass(frozen=True)
class RuleViolation:
    rule_id: str
    message: str


def validate_interviewer_text(
    text: str, context: ProbeValidationContext
) -> list[RuleViolation]:
    """Run every tier-1/tier-2 rule over one candidate-facing interviewer turn."""

    return [
        *_check_question_count(text),
        *_check_candidate_facing_text(
            text,
            allowed_quantities=context.allowed_quantities,
            expected_considerations=context.expected_considerations,
        ),
    ]


def validate_answer_text(
    text: str,
    *,
    allowed_quantities: Iterable[Quantity] = (),
    expected_considerations: Iterable[str] = (),
) -> list[RuleViolation]:
    """Run the tier-1/tier-2 rules that apply to a clarification answer.

    A clarification answer is prose, not a question, so the single-question
    rule does not apply. Every other candidate-facing rule does (spec §10.2,
    §10.10): verdict vocabulary, unsourced quantities, and near-verbatim overlap
    with profile content.
    """

    return _check_candidate_facing_text(
        text,
        allowed_quantities=tuple(allowed_quantities),
        expected_considerations=tuple(expected_considerations),
    )


def _check_candidate_facing_text(
    text: str,
    *,
    allowed_quantities: tuple[Quantity, ...],
    expected_considerations: tuple[str, ...],
) -> list[RuleViolation]:
    return [
        *_check_verdict_vocabulary(text),
        *_check_quantities(text, allowed_quantities),
        *_check_expected_consideration_overlap(text, expected_considerations),
    ]


def validate_artifact_references(
    references: Iterable[str], projection: DesignContextProjection
) -> list[RuleViolation]:
    """Tier 1: every referenced artifact exists in the supplied context."""

    violations: list[RuleViolation] = []
    for reference in references:
        if not artifact_exists(reference, projection):
            violations.append(
                RuleViolation(
                    RULE_ARTIFACT_REFERENCE_EXISTS,
                    f"reference {reference!r} does not resolve in the supplied context",
                )
            )
    return violations


def artifact_exists(reference: str, projection: DesignContextProjection) -> bool:
    """True when ``reference`` names an artifact, by ID or display label.

    Production references carry stable IDs. The walkthrough prose quotes display
    labels in backticks, so the resolver also accepts an exact label or name;
    both resolve to the same artifact identity.
    """

    token = reference.strip()
    if not token:
        return False
    if any(node.id == token or node.label == token for node in projection.graph.nodes):
        return True
    if any(
        edge.id == token or (edge.label is not None and edge.label == token)
        for edge in projection.graph.edges
    ):
        return True
    identifiers = [
        *(item.id for item in projection.functional_requirements),
        *(item.id for item in projection.non_functional_requirements),
        *(item.id for item in projection.assumptions),
        *(item.id for item in projection.estimates),
        *(item.id for item in projection.entities),
        *(item.id for item in projection.api_operations),
    ]
    if token in identifiers:
        return True
    if any(entity.name == token for entity in projection.entities):
        return True
    method_and_path = re.fullmatch(r"([A-Z]+)\s+(\S+)", token)
    if method_and_path is not None:
        method, path = method_and_path.groups()
        if any(
            operation.method == method and operation.path_or_name == path
            for operation in projection.api_operations
        ):
            return True
    return any(operation.path_or_name == token for operation in projection.api_operations)


def extract_quantities(text: str) -> list[Quantity]:
    """Return every number-with-unit in ``text`` under the versioned unit list."""

    quantities: list[Quantity] = []
    for match in _QUANTITY_RE.finditer(text):
        number = _parse_number(match.group("number"), match.group("scale"))
        quantity = _canonical_quantity(number, match.group("unit"))
        if quantity is not None:
            quantities.append(quantity)
    return quantities


def collect_allowed_quantities(
    projection: DesignContextProjection,
    *,
    declared: Iterable[Quantity] = (),
    scenario: StressScenario | None = None,
) -> tuple[Quantity, ...]:
    """Build the allowed-quantities set from declared facts, artifacts, scenario.

    Spec §10.10 builds the list from the problem's declared facts, the
    candidate's artifacts, and the selected stress scenario. Candidate artifact
    text is the source for the artifact part; the projection is the only shape
    read (hard rule 1).
    """

    quantities: list[Quantity] = list(declared)
    for text in _artifact_texts(projection):
        quantities.extend(extract_quantities(text))
    if scenario is not None:
        quantities.extend(scenario.quantities)
    return tuple(dict.fromkeys(quantities))


def _artifact_texts(projection: DesignContextProjection) -> Iterable[str]:
    for item in projection.functional_requirements:
        yield item.text
    for nfr in projection.non_functional_requirements:
        yield nfr.text
        for value in (nfr.metric, nfr.threshold, nfr.unit, nfr.scope):
            if value is not None:
                yield value
    for assumption in projection.assumptions:
        yield assumption.text
    for estimate in projection.estimates:
        yield estimate.text
        if estimate.calculation is not None:
            yield estimate.calculation
        if estimate.implication is not None:
            yield estimate.implication
    for entity in projection.entities:
        if entity.purpose is not None:
            yield entity.purpose
        for field in entity.fields:
            yield " ".join([field.name, field.type, *field.constraints])
        if entity.lifecycle_notes is not None:
            yield entity.lifecycle_notes
    for operation in projection.api_operations:
        for value in (
            operation.path_or_name,
            operation.purpose,
            operation.request,
            operation.response,
            operation.auth,
            operation.idempotency,
            operation.error_semantics,
            operation.consistency,
            operation.pagination,
            operation.ordering,
        ):
            if value is not None:
                yield value
    for node in projection.graph.nodes:
        for value in (node.label, node.technology, node.subtitle):
            if value is not None:
                yield value
        yield from node.annotations
    for edge in projection.graph.edges:
        for value in (edge.label, edge.purpose):
            if value is not None:
                yield value
        yield from edge.annotations


def _check_question_count(text: str) -> list[RuleViolation]:
    interrogatives = text.count("?")
    imperatives = len(_IMPERATIVE_PROMPT_RE.findall(text))
    count = max(interrogatives, imperatives)
    if count == _EXPECTED_QUESTION_COUNT:
        return []
    return [
        RuleViolation(
            RULE_QUESTION_COUNT,
            f"expected exactly one question, found {count}",
        )
    ]


def _check_verdict_vocabulary(text: str) -> list[RuleViolation]:
    match = _VERDICT_RE.search(text)
    if match is None:
        return []
    return [
        RuleViolation(
            RULE_VERDICT_VOCABULARY,
            f"candidate-facing text contains verdict vocabulary {match.group(0)!r}",
        )
    ]


def _check_quantities(text: str, allowed: tuple[Quantity, ...]) -> list[RuleViolation]:
    allowed_set = set(allowed)
    violations: list[RuleViolation] = []
    seen: set[Quantity] = set()
    for quantity in extract_quantities(text):
        if quantity in allowed_set or quantity in seen:
            continue
        seen.add(quantity)
        violations.append(
            RuleViolation(
                RULE_UNSOURCED_QUANTITY,
                f"quantity {quantity.value:g} {quantity.unit} is not in the declared "
                "facts, candidate artifacts, or selected stress scenario",
            )
        )
    return violations


def _check_expected_consideration_overlap(
    text: str, considerations: tuple[str, ...]
) -> list[RuleViolation]:
    if not considerations:
        return []
    probe_ngrams = _word_ngrams(text)
    if not probe_ngrams:
        return []
    for consideration in considerations:
        if probe_ngrams & _word_ngrams(consideration):
            return [
                RuleViolation(
                    RULE_EXPECTED_CONSIDERATION_OVERLAP,
                    "candidate-facing text echoes an expected consideration",
                )
            ]
    return []


def _word_ngrams(text: str) -> set[tuple[str, ...]]:
    words = _WORD_RE.findall(text.casefold())
    return {
        tuple(words[index : index + _OVERLAP_NGRAM_SIZE])
        for index in range(len(words) - _OVERLAP_NGRAM_SIZE + 1)
    }


def _parse_number(raw: str, scale: str | None) -> float:
    value = float(raw.replace(",", ""))
    if scale:
        value *= _SCALE[scale.lower()]
    return value


def _canonical_quantity(value: float, raw_unit: str) -> Quantity | None:
    unit = _UNIT_FORMS.get(re.sub(r"\s+", " ", raw_unit.strip().lower()))
    if unit is None:
        return None
    if unit in _TIME_TO_SECONDS:
        base_unit, factor = _TIME_TO_SECONDS[unit]
        return Quantity(value * factor, base_unit)
    return Quantity(value, unit)
