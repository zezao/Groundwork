"""Deterministic grounding and tier-1/tier-2 validation for clarification.

Canonical rules: spec §4 (Phase 1), §10.2, and §10.10. Model output is untrusted.
The backend resolves every supporting fact ID against the pinned profile's
answerable facts, applies the shared candidate-facing lint rules, and adds the
clarification-specific technology/pattern rule. Any failure replaces the answer
with the standard "not specified" fallback; a clarification answer is never
silently weakened or rewritten into a different claim.

A rejection is recorded by stable rule ID (counts only, never content).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from groundwork.contracts import ClarificationAnswerResult
from groundwork.deep_dives.validation import RuleViolation, validate_answer_text

from .policy import NOT_SPECIFIED_TEXT, ClarificationProfileView, fact_corpus
from .technology_terms import TECHNOLOGY_AND_PATTERN_TERMS

#: Tier-1 grounding rule ids.
RULE_MISSING_SUPPORTING_FACT = "tier1.missing_supporting_fact"
RULE_UNKNOWN_SUPPORTING_FACT = "tier1.unknown_supporting_fact"
RULE_EMPTY_ANSWER = "tier1.empty_answer"
RULE_FACT_ID_ONLY_ANSWER = "tier1.fact_id_only_answer"

#: Tier-2 clarification rule id (spec §10.2).
RULE_TECHNOLOGY_NAME = "tier2.technology_name"


@dataclass(frozen=True)
class ClarificationDecision:
    """What the backend will persist and return for one model answer."""

    answer: str
    supporting_fact_ids: tuple[str, ...]
    grounded: bool
    violations: tuple[RuleViolation, ...]

    @property
    def fallback_applied(self) -> bool:
        return not self.grounded


def decide_clarification(
    result: ClarificationAnswerResult, view: ClarificationProfileView
) -> ClarificationDecision:
    """Accept a grounded answer or substitute the not-specified fallback."""

    answer = result.answer.strip()
    if not answer:
        return _fallback(
            (RuleViolation(RULE_EMPTY_ANSWER, "the answer is blank"),)
        )
    if _is_not_specified(answer):
        return ClarificationDecision(
            answer=NOT_SPECIFIED_TEXT,
            supporting_fact_ids=(),
            grounded=False,
            violations=(),
        )

    citations = tuple(dict.fromkeys(result.supporting_fact_ids))
    violations: list[RuleViolation] = []
    if not citations:
        violations.append(
            RuleViolation(
                RULE_MISSING_SUPPORTING_FACT,
                "the answer cites no supporting fact",
            )
        )
    if any(citation not in view.answerable_fact_ids for citation in citations):
        violations.append(
            RuleViolation(
                RULE_UNKNOWN_SUPPORTING_FACT,
                "the answer cites a fact that is not in the answerable fact set",
            )
        )

    violations.extend(
        validate_answer_text(
            answer,
            allowed_quantities=view.allowed_quantities,
            expected_considerations=view.expected_considerations,
        )
    )
    technology_violation = _technology_name_violation(answer, view)
    if technology_violation is not None:
        violations.append(technology_violation)

    if violations:
        return _fallback(tuple(violations))
    sanitized = strip_internal_fact_ids(answer, view)
    if not sanitized:
        return _fallback(
            (
                RuleViolation(
                    RULE_FACT_ID_ONLY_ANSWER,
                    "the answer contained only an internal fact identifier",
                ),
            )
        )
    return ClarificationDecision(
        answer=sanitized,
        supporting_fact_ids=citations,
        grounded=True,
        violations=(),
    )


def _fallback(violations: tuple[RuleViolation, ...]) -> ClarificationDecision:
    return ClarificationDecision(
        answer=NOT_SPECIFIED_TEXT,
        supporting_fact_ids=(),
        grounded=False,
        violations=violations,
    )


def _is_not_specified(answer: str) -> bool:
    normalized = " ".join(answer.split()).casefold()
    return normalized == " ".join(NOT_SPECIFIED_TEXT.split()).casefold()


#: Internal fact identifiers use a stable ``F_`` prefix. The generic token also
#: catches an identifier the model invents, so it cannot leak either.
_FACT_ID_TOKEN = r"F_[A-Z0-9_]+"

_ATTRIBUTION = (
    r"(?:(?:according to|based on|per|from)|(?:as\s+)?"
    r"(?:stated|specified|defined|noted|described|listed|given)\s+(?:in|by))"
)


def strip_internal_fact_ids(answer: str, view: ClarificationProfileView) -> str:
    """Remove internal fact identifiers from a candidate-facing answer.

    The answer keeps its meaning: only identifiers the candidate cannot
    interpret are dropped, along with the attribution phrases that introduced
    them. The supporting fact IDs remain in the structured response and the
    stored record (spec §4, §10.2).
    """

    token = _fact_id_token(view)
    cleaned = answer
    cleaned = re.sub(
        rf"\s*[\(\[]\s*(?:(?:see|source|reference|ref|per|from)\s*:?\s*)?"
        rf"(?:{token})\s*[\)\]]",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        rf"\s*,\s*{_ATTRIBUTION}\s+(?:the\s+)?(?:{token})\s*,",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        rf"{_ATTRIBUTION}\s+(?:the\s+)?(?:{token})\b\s*[,:;]?\s*",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        rf"\b(?:{token})\b\s+"
        r"(?:states|says|specifies|notes|indicates|defines)\s+(?:that\s+)?",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        rf"\b(?:{token})\b\s*[:;]\s*", "", cleaned, flags=re.IGNORECASE
    )
    cleaned = re.sub(rf"\b(?:{token})\b", "", cleaned, flags=re.IGNORECASE)
    return _tidy_answer(cleaned)


def _fact_id_token(view: ClarificationProfileView) -> str:
    """Match every internal identifier in the pinned fact set, plus the pattern."""

    ids = sorted((fact.id for fact in view.facts), key=len, reverse=True)
    alternatives = [re.escape(item) for item in ids]
    alternatives.append(_FACT_ID_TOKEN)
    return "(?:" + "|".join(alternatives) + ")"


def _tidy_answer(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text)
    cleaned = cleaned.replace("``", "")
    cleaned = re.sub(r"\s+([,.;:!?])", r"\1", cleaned)
    cleaned = re.sub(r"[,;:]\s*([.!?])", r"\1", cleaned)
    cleaned = re.sub(r"([,;:])(?:\s*[,;:])+", r"\1", cleaned)
    cleaned = re.sub(r"\(\s*\)|\[\s*\]", "", cleaned)
    cleaned = cleaned.strip().strip(" ,;:-")
    if cleaned and cleaned[0].islower():
        cleaned = cleaned[0].upper() + cleaned[1:]
    if cleaned and cleaned[-1].isalnum():
        cleaned += "."
    return cleaned


def _technology_name_violation(
    answer: str, view: ClarificationProfileView
) -> RuleViolation | None:
    corpus = fact_corpus(view.facts)
    for term in TECHNOLOGY_AND_PATTERN_TERMS:
        pattern = _term_pattern(term)
        if pattern.search(answer) and pattern.search(corpus) is None:
            return RuleViolation(
                RULE_TECHNOLOGY_NAME,
                "the answer names a technology or pattern absent from the facts",
            )
    return None


_PATTERN_CACHE: dict[str, re.Pattern[str]] = {}


def _term_pattern(term: str) -> re.Pattern[str]:
    cached = _PATTERN_CACHE.get(term)
    if cached is not None:
        return cached
    escaped = re.escape(term).replace(r"\ ", r"\s+")
    pattern = re.compile(rf"\b{escaped}(?:s|es)?\b", re.IGNORECASE)
    _PATTERN_CACHE[term] = pattern
    return pattern
