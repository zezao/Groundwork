"""Phase 1 clarification policy constants and profile-derived fact sets.

Canonical rules: ``docs/spec/spec.md`` §4 (Phase 1) and §10.2. The policy is
application data: the answerable facts, unspecified areas, question budget, and
clarification policy all come from the pinned problem profile. Nothing here
reads a task document at runtime.

The standard fallback is the only answer the backend may substitute when the
model's answer is unsupported by the problem definition or fails a tier-1/tier-2
check. It deliberately names no technology, pattern, or design choice.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from groundwork.catalog.profile import CatalogFact, ProblemProfile
from groundwork.deep_dives.validation import Quantity, extract_quantities

#: The verbatim fallback from the URL Shortener clarification policy (spec §4).
NOT_SPECIFIED_TEXT = (
    "That is not specified by the problem; you may state an assumption and "
    "defend it."
)

#: Version of the clarification prompt template. Persisted on each answer.
CLARIFICATION_PROMPT_VERSION = "1"


@dataclass(frozen=True)
class ClarificationProfileView:
    """The private, clarification-relevant slice of one problem profile."""

    problem_id: str
    problem_version: str
    public_prompt: str
    max_questions: int
    facts: tuple[CatalogFact, ...]
    answerable_fact_ids: frozenset[str]
    allowed_quantities: tuple[Quantity, ...]
    expected_considerations: tuple[str, ...]
    clarification_policy: tuple[str, ...]
    unspecified_areas: tuple[str, ...]


def build_profile_view(profile: ProblemProfile) -> ClarificationProfileView:
    """Derive the grounded clarification inputs from the pinned profile."""

    facts = tuple(profile.facts)
    answerable = frozenset(fact.id for fact in facts if fact.answerable)
    allowed: list[Quantity] = []
    for fact in facts:
        # The declared fact text is the primary source (spec §10.10); numeric
        # facts additionally carry structured value/unit fields.
        allowed.extend(extract_quantities(fact.text))
        if fact.value is not None and fact.unit is not None:
            allowed.extend(extract_quantities(f"{fact.value} {fact.unit}"))
    considerations: list[str] = []
    for concern in profile.concerns:
        considerations.extend(concern.expected_considerations)
    return ClarificationProfileView(
        problem_id=profile.problem_id,
        problem_version=profile.problem_version,
        public_prompt=profile.public_prompt,
        max_questions=profile.clarification_max_questions,
        facts=facts,
        answerable_fact_ids=answerable,
        allowed_quantities=tuple(dict.fromkeys(allowed)),
        expected_considerations=_dedupe(considerations),
        clarification_policy=tuple(profile.clarification_policy),
        unspecified_areas=tuple(area.text for area in profile.unspecified_areas),
    )


def fact_corpus(facts: Iterable[CatalogFact]) -> str:
    """The text the technology/pattern lint treats as already in the problem."""

    return "\n".join(fact.text for fact in facts)


def _dedupe(values: Iterable[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(values))
