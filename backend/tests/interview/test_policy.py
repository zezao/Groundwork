"""Grounding and tier-1/tier-2 decisions for clarification answers (spec §4, §10.2)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from groundwork.catalog import get_problem
from groundwork.contracts import ClarificationAnswerResult
from groundwork.deep_dives.validation import (
    RULE_EXPECTED_CONSIDERATION_OVERLAP,
    RULE_UNSOURCED_QUANTITY,
    RULE_VERDICT_VOCABULARY,
)
from groundwork.interview.policy import NOT_SPECIFIED_TEXT, build_profile_view
from groundwork.interview.validation import (
    RULE_EMPTY_ANSWER,
    RULE_FACT_ID_ONLY_ANSWER,
    RULE_MISSING_SUPPORTING_FACT,
    RULE_TECHNOLOGY_NAME,
    RULE_UNKNOWN_SUPPORTING_FACT,
    decide_clarification,
)


@pytest.fixture(scope="module")
def view():
    return build_profile_view(get_problem("url-shortener"))


def _decide(view, answer: str, ids: list[str]):
    return decide_clarification(
        ClarificationAnswerResult(answer=answer, supporting_fact_ids=ids), view
    )


def test_grounded_answer_from_a_fact_is_accepted(view) -> None:
    decision = _decide(
        view,
        "Short codes are exactly 7 characters drawn from [a-zA-Z0-9].",
        ["F_CODE_FORMAT"],
    )

    assert decision.grounded is True
    assert decision.supporting_fact_ids == ("F_CODE_FORMAT",)
    assert decision.violations == ()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (
            "According to F_CODE_FORMAT, short codes are exactly 7 characters "
            "drawn from [a-zA-Z0-9].",
            "Short codes are exactly 7 characters drawn from [a-zA-Z0-9].",
        ),
        (
            "Short codes are exactly 7 characters drawn from [a-zA-Z0-9] "
            "(F_CODE_FORMAT).",
            "Short codes are exactly 7 characters drawn from [a-zA-Z0-9].",
        ),
        (
            "Short codes are exactly 7 characters drawn from [a-zA-Z0-9]; "
            "per F_CODE_FORMAT.",
            "Short codes are exactly 7 characters drawn from [a-zA-Z0-9].",
        ),
        (
            "F_CODE_FORMAT: short codes are exactly 7 characters drawn from "
            "[a-zA-Z0-9].",
            "Short codes are exactly 7 characters drawn from [a-zA-Z0-9].",
        ),
        (
            "The short codes are exactly 7 characters drawn from [a-zA-Z0-9], "
            "according to F_CODE_FORMAT.",
            "The short codes are exactly 7 characters drawn from [a-zA-Z0-9].",
        ),
        (
            "Short codes are exactly 7 characters drawn from [a-zA-Z0-9], as "
            "defined by F_CODE_FORMAT.",
            "Short codes are exactly 7 characters drawn from [a-zA-Z0-9].",
        ),
    ],
)
def test_internal_fact_ids_are_removed_from_answer_text(
    view, raw: str, expected: str
) -> None:
    decision = _decide(view, raw, ["F_CODE_FORMAT"])

    assert decision.grounded is True
    assert decision.answer == expected
    assert decision.supporting_fact_ids == ("F_CODE_FORMAT",)


def test_answer_that_is_only_an_internal_fact_id_falls_back(view) -> None:
    decision = _decide(view, "F_CODE_FORMAT", ["F_CODE_FORMAT"])

    assert decision.grounded is False
    assert decision.answer == NOT_SPECIFIED_TEXT
    assert {violation.rule_id for violation in decision.violations} == {
        RULE_FACT_ID_ONLY_ANSWER
    }


def test_numeric_fact_text_is_accepted(view) -> None:
    decision = _decide(
        view,
        "The upper bound on p99 redirect latency is 100 ms.",
        ["F_REDIRECT_LATENCY"],
    )

    assert decision.grounded is True
    assert decision.violations == ()


def test_unknown_fact_id_falls_back(view) -> None:
    decision = _decide(view, "Short codes are 7 characters.", ["F_NOT_A_FACT"])

    assert decision.grounded is False
    assert decision.answer == NOT_SPECIFIED_TEXT
    assert decision.supporting_fact_ids == ()
    assert {violation.rule_id for violation in decision.violations} == {
        RULE_UNKNOWN_SUPPORTING_FACT
    }


def test_missing_supporting_fact_falls_back(view) -> None:
    decision = _decide(view, "Short codes are exactly 7 characters.", [])

    assert decision.grounded is False
    assert decision.answer == NOT_SPECIFIED_TEXT
    assert {violation.rule_id for violation in decision.violations} == {
        RULE_MISSING_SUPPORTING_FACT
    }


def test_blank_answer_falls_back(view) -> None:
    decision = _decide(view, "   ", ["F_CODE_FORMAT"])

    assert decision.grounded is False
    assert {violation.rule_id for violation in decision.violations} == {
        RULE_EMPTY_ANSWER
    }


def test_verdict_vocabulary_falls_back(view) -> None:
    decision = _decide(
        view,
        "That is a good answer; the correct code length is 7 characters.",
        ["F_CODE_FORMAT"],
    )

    assert decision.grounded is False
    assert RULE_VERDICT_VOCABULARY in {
        violation.rule_id for violation in decision.violations
    }


def test_unsourced_quantity_falls_back(view) -> None:
    decision = _decide(
        view,
        "The p99 upper bound is 250 ms.",
        ["F_REDIRECT_LATENCY"],
    )

    assert decision.grounded is False
    assert RULE_UNSOURCED_QUANTITY in {
        violation.rule_id for violation in decision.violations
    }


def test_equivalent_quantity_forms_are_accepted(view) -> None:
    decision = _decide(
        view,
        "The p99 upper bound is 0.1 s.",
        ["F_REDIRECT_LATENCY"],
    )

    assert decision.grounded is True


def test_technology_name_absent_from_facts_falls_back(view) -> None:
    decision = _decide(
        view,
        "Put the links in a Redis cache and shard the database.",
        ["F_CODE_FORMAT"],
    )

    assert decision.grounded is False
    assert RULE_TECHNOLOGY_NAME in {
        violation.rule_id for violation in decision.violations
    }


def test_technology_word_present_in_facts_is_not_a_violation(view) -> None:
    decision = _decide(
        view,
        "A successful redirect returns an HTTP 3xx response.",
        ["F_REDIRECT_STATUS"],
    )

    assert decision.grounded is True


def test_deliberate_not_specified_answer_is_accepted_without_a_counter(view) -> None:
    decision = _decide(view, NOT_SPECIFIED_TEXT, [])

    assert decision.grounded is False
    assert decision.answer == NOT_SPECIFIED_TEXT
    assert decision.violations == ()


def test_expected_consideration_overlap_falls_back(view) -> None:
    # The overlap rule compares normalized word 6-grams, so the probe needs six
    # shared words. The URL Shortener profile's own considerations are shorter.
    long_view = replace(
        view, expected_considerations=("one two three four five six",)
    )
    decision = _decide(
        long_view,
        "one two three four five six seven",
        ["F_CODE_FORMAT"],
    )

    assert decision.grounded is False
    assert RULE_EXPECTED_CONSIDERATION_OVERLAP in {
        violation.rule_id for violation in decision.violations
    }


def test_profile_specific_units_are_recognized(view) -> None:
    availability = _decide(
        view,
        "Redirect availability is at least 99.99 percent.",
        ["F_REDIRECT_AVAILABILITY"],
    )
    volume = _decide(
        view,
        "Baseline redirect volume is 100000000 redirects/day.",
        ["F_REDIRECT_VOLUME"],
    )

    assert availability.grounded is True
    assert volume.grounded is True
