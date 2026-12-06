"""Judge input/output and static-finding contracts (spec §8.2, §10.7–§10.8).

``StaticFinding`` is a fixed generic container; the set of check kinds is
versioned application configuration, so adding a kind never versions this
contract. A finding is a fact: it carries no status and no verdict vocabulary.
The judge output never carries static findings; the backend merges them.
"""

from __future__ import annotations

import re
from enum import StrEnum

from pydantic import Field, model_validator

from .base import (
    MAX_LIST_ITEMS,
    ContractModel,
    Identifier,
    ShortText,
    Text,
)
from .projection import DesignContextProjection
from .references import ArtifactRef
from .version import JUDGE_INPUT_SCHEMA_VERSION, JUDGE_OUTPUT_SCHEMA_VERSION

_VERDICT_VOCABULARY = re.compile(
    r"\b(pass|fail|partial|score|correct|incorrect|good|bad)\b", re.IGNORECASE
)
_CHECK_KIND = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$")


class StaticFinding(ContractModel):
    finding_id: Identifier
    kind: ShortText
    artifact_refs: list[ArtifactRef] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)
    fact_text: Text

    @model_validator(mode="after")
    def _fact_not_verdict(self) -> StaticFinding:
        if not _CHECK_KIND.fullmatch(self.kind):
            raise ValueError("kind must be a dotted identifier such as graph.orphan_node")
        if _VERDICT_VOCABULARY.search(self.fact_text):
            raise ValueError("fact_text must not contain verdict vocabulary")
        return self


class CriterionStatus(StrEnum):
    PASS = "pass"
    PARTIAL = "partial"
    FAIL = "fail"


class Evidence(ContractModel):
    reference: ArtifactRef
    #: Optional for short fields; required for a long field (spec §10.10).
    excerpt: Text | None = None


class CriterionResult(ContractModel):
    criterion_id: Identifier
    status: CriterionStatus
    rationale: Text
    evidence: list[Evidence] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)
    strengths: list[Text] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)
    gaps: list[Text] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)
    improvements: list[Text] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)


class JudgeOutput(ContractModel):
    schema_version: int = JUDGE_OUTPUT_SCHEMA_VERSION
    criteria: list[CriterionResult] = Field(min_length=1, max_length=MAX_LIST_ITEMS)


class RubricCriterion(ContractModel):
    criterion_id: Identifier
    dimension: ShortText
    title: ShortText
    guidance: Text


class Rubric(ContractModel):
    rubric_id: Identifier
    version: ShortText
    criteria: list[RubricCriterion] = Field(min_length=1, max_length=MAX_LIST_ITEMS)


class JudgeProblemContext(ContractModel):
    """Problem content attached separately from the candidate projection."""

    problem_id: Identifier
    problem_version: ShortText
    public_prompt: Text
    difficulty: ShortText


class DeterministicValidationFinding(ContractModel):
    code: ShortText
    message: Text
    artifact_id: Identifier | None = None


class JudgeInput(ContractModel):
    schema_version: int = JUDGE_INPUT_SCHEMA_VERSION
    problem: JudgeProblemContext
    design_context: DesignContextProjection
    rubric: Rubric
    static_findings: list[StaticFinding] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)
    check_kind_set_version: ShortText
    graph_validation: list[DeterministicValidationFinding] = Field(
        default_factory=list, max_length=MAX_LIST_ITEMS
    )
