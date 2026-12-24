"""Versioned problem definitions and knowledge profiles (spec §9, §14).

The catalog is versioned application data: a checked-in JSON profile is parsed
into these frozen models once per process. Nothing here reads a task document
at runtime; the profile is the runtime source of truth and is validated when it
is loaded.

The private parts of a profile (facts, stress scenarios, concerns, rubric, and
reference solution) are never exposed by the catalog API. Only the public
prompt, title, difficulty, and version references are candidate-facing.
"""

from __future__ import annotations

import json
from enum import StrEnum
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from groundwork.contracts.base import Identifier, ShortText, Text

PROFILE_SCHEMA_VERSION = 2
SUPPORTED_PROFILE_SCHEMA_VERSIONS = frozenset({PROFILE_SCHEMA_VERSION})


class CatalogValidationError(ValueError):
    """A bundled problem profile is internally inconsistent."""

    def __init__(self, problems: list[str]) -> None:
        self.problems = problems
        super().__init__("; ".join(problems))


class ProfileModel(BaseModel):
    """Strict, immutable application-data model."""

    model_config = ConfigDict(extra="forbid", frozen=True, validate_default=True)


class Difficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


Multiplier = Annotated[float, Field(gt=0)]


class CatalogFact(ProfileModel):
    """One stable problem fact.

    Numeric facts (NFR anchors and workload baselines) carry ``value`` and
    ``unit``; product facts leave both null. Only ``answerable`` facts form the
    clarification reference set (spec §4, §10.2).
    """

    id: Identifier
    text: Text
    answerable: bool = True
    value: float | None = None
    unit: ShortText | None = None

    @model_validator(mode="after")
    def _numeric_pair(self) -> CatalogFact:
        if (self.value is None) != (self.unit is None):
            raise ValueError("value and unit must be set together")
        return self


class UnspecifiedArea(ProfileModel):
    id: Identifier
    text: Text


class StressScenario(ProfileModel):
    """A profile-defined hypothetical that exceeds its baseline by a multiplier."""

    id: Identifier
    baseline_fact_id: Identifier
    stressed_value: float
    unit: ShortText
    min_multiplier: Multiplier
    expected_behavior: Text
    related_concern_ids: list[Identifier] = Field(default_factory=list)


class Concern(ProfileModel):
    """A critical engineering concern with concept-level probe seeds."""

    id: Identifier
    category: ShortText
    relevance: Text
    design_signals: list[ShortText] = Field(default_factory=list)
    probe_seeds: list[Identifier] = Field(default_factory=list)
    expected_considerations: list[ShortText] = Field(default_factory=list)
    related_requirement_nfr_areas: list[ShortText] = Field(default_factory=list)
    rubric_criterion_ids: list[Identifier] = Field(default_factory=list)


class RubricCriterion(ProfileModel):
    id: Identifier
    dimension: ShortText
    description: Text
    evidence_expected: Text
    pass_looks_like: Text
    partial_looks_like: Text
    fail_looks_like: Text


class AllowedQuantity(ProfileModel):
    source_id: Identifier
    quantity: ShortText
    unit: ShortText
    notes: Text | None = None


class ReferenceAlternative(ProfileModel):
    decision: ShortText
    option_a: ShortText
    option_b: ShortText
    trade_off: Text


class ReferenceSection(ProfileModel):
    """One ordered, problem-specific section of an educational reference solution.

    Section keys are stable identifiers local to the reference solution and are
    rendered in list order. Titles are candidate-facing labels, so a problem
    author names its own design areas instead of reusing another problem's
    field names.
    """

    key: Identifier
    title: ShortText
    content: Text


class ReferenceSolution(ProfileModel):
    requirements_restated: Text
    sections: list[ReferenceSection] = Field(min_length=1)
    alternatives: list[ReferenceAlternative] = Field(default_factory=list)
    strong_deep_dive: list[Text] = Field(default_factory=list)


class CalibrationManifestEntry(ProfileModel):
    fixture_id: ShortText
    fixture_class: ShortText
    deep_dive_coverage: ShortText
    held_out: bool = False
    notes: Text | None = None


class ProblemProfile(ProfileModel):
    """A complete versioned problem definition plus knowledge profile."""

    schema_version: int = PROFILE_SCHEMA_VERSION
    problem_id: Identifier
    title: ShortText
    difficulty: Difficulty
    public_prompt: Text

    problem_version: ShortText
    knowledge_profile_id: Identifier
    knowledge_profile_version: ShortText
    rubric_id: Identifier
    rubric_version: ShortText
    interviewer_profile_id: Identifier
    interviewer_profile_version: ShortText

    facts: list[CatalogFact]
    unspecified_areas: list[UnspecifiedArea]
    clarification_max_questions: int = Field(default=5, ge=1, le=20)
    clarification_policy: list[Text] = Field(default_factory=list)

    stress_scenarios: list[StressScenario]
    functional_requirement_areas: list[Text] = Field(default_factory=list)
    nfr_dimensions: list[Text] = Field(default_factory=list)
    core_entity_guidance: list[Text] = Field(default_factory=list)
    api_considerations: list[Text] = Field(default_factory=list)
    architecture_considerations: list[Text] = Field(default_factory=list)

    concerns: list[Concern]
    rubric_criteria: list[RubricCriterion]
    allowed_quantities: list[AllowedQuantity] = Field(default_factory=list)
    reference_solution: ReferenceSolution
    calibration_manifest: list[CalibrationManifestEntry] = Field(default_factory=list)

    source_draft: ShortText | None = None

    @field_validator("schema_version")
    @classmethod
    def _supported_schema_version(cls, value: int) -> int:
        if value not in SUPPORTED_PROFILE_SCHEMA_VERSIONS:
            raise ValueError(
                f"unsupported problem profile schema_version {value}; "
                f"expected {PROFILE_SCHEMA_VERSION}"
            )
        return value

    def answerable_fact_ids(self) -> list[str]:
        return [fact.id for fact in self.facts if fact.answerable]


def _duplicates(values: list[str]) -> list[str]:
    seen: set[str] = set()
    duplicated: list[str] = []
    for value in values:
        if value in seen and value not in duplicated:
            duplicated.append(value)
        seen.add(value)
    return duplicated


def validate_problem_profile(profile: ProblemProfile) -> None:
    """Validate a profile's internal structure deterministically.

    The stress-scenario check is the deterministic profile validator required by
    spec §9 and §14: a scenario must exceed its declared baseline by its declared
    multiplier, in the baseline's canonical unit.
    """

    problems: list[str] = []

    for label, ids in (
        ("fact", [fact.id for fact in profile.facts]),
        ("unspecified area", [area.id for area in profile.unspecified_areas]),
        ("stress scenario", [scenario.id for scenario in profile.stress_scenarios]),
        ("concern", [concern.id for concern in profile.concerns]),
        ("rubric criterion", [criterion.id for criterion in profile.rubric_criteria]),
    ):
        duplicates = _duplicates(ids)
        if duplicates:
            problems.append(f"duplicate {label} id(s): {', '.join(sorted(duplicates))}")

    duplicate_section_keys = _duplicates(
        [section.key for section in profile.reference_solution.sections]
    )
    if duplicate_section_keys:
        problems.append(
            "duplicate reference solution section key(s): "
            f"{', '.join(sorted(duplicate_section_keys))}"
        )

    facts = {fact.id: fact for fact in profile.facts}
    concerns = {concern.id: concern for concern in profile.concerns}
    criteria = {criterion.id for criterion in profile.rubric_criteria}

    for scenario in profile.stress_scenarios:
        baseline = facts.get(scenario.baseline_fact_id)
        if baseline is None:
            problems.append(
                f"stress scenario {scenario.id!r} references unknown baseline "
                f"{scenario.baseline_fact_id!r}"
            )
            continue
        if baseline.value is None or baseline.unit is None:
            problems.append(
                f"stress scenario {scenario.id!r} baseline "
                f"{scenario.baseline_fact_id!r} has no numeric value"
            )
            continue
        if scenario.unit != baseline.unit:
            problems.append(
                f"stress scenario {scenario.id!r} unit {scenario.unit!r} does not "
                f"match baseline unit {baseline.unit!r}"
            )
            continue
        required = baseline.value * scenario.min_multiplier
        if scenario.stressed_value < required:
            problems.append(
                f"stress scenario {scenario.id!r} value {scenario.stressed_value} "
                f"does not exceed baseline {scenario.baseline_fact_id!r} "
                f"({baseline.value}) by its declared {scenario.min_multiplier}x "
                f"minimum ({required})"
            )
        for concern_id in scenario.related_concern_ids:
            if concern_id not in concerns:
                problems.append(
                    f"stress scenario {scenario.id!r} references unknown concern "
                    f"{concern_id!r}"
                )

    covered_criteria: set[str] = set()
    for concern in profile.concerns:
        if not concern.rubric_criterion_ids:
            problems.append(f"concern {concern.id!r} references no rubric criterion")
        for criterion_id in concern.rubric_criterion_ids:
            if criterion_id not in criteria:
                problems.append(
                    f"concern {concern.id!r} references unknown rubric criterion "
                    f"{criterion_id!r}"
                )
            covered_criteria.add(criterion_id)

    for criterion_id in sorted(criteria - covered_criteria):
        problems.append(f"rubric criterion {criterion_id!r} is not covered by any concern")

    for quantity in profile.allowed_quantities:
        known = quantity.source_id in facts or any(
            scenario.id == quantity.source_id for scenario in profile.stress_scenarios
        )
        if not known:
            problems.append(
                f"allowed quantity references unknown source {quantity.source_id!r}"
            )

    if problems:
        raise CatalogValidationError(problems)


def parse_problem_profile(payload: object) -> ProblemProfile:
    profile = ProblemProfile.model_validate(payload)
    validate_problem_profile(profile)
    return profile


def load_problem_profile(path: Path) -> ProblemProfile:
    return parse_problem_profile(json.loads(path.read_text(encoding="utf-8")))
