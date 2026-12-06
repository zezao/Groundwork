"""Deterministic pre-parse normalization (spec §10.1, §15)."""

from __future__ import annotations

import json

import pytest
from llm_gateway_support import PROBE

from groundwork.llm_gateway import normalize_payload


def _json() -> str:
    return json.dumps(PROBE)


def test_plain_object_is_unchanged() -> None:
    result = normalize_payload(_json())
    assert result.text == _json()
    assert result.applied is False
    assert result.looks_like_object is True


def test_strips_bom() -> None:
    result = normalize_payload("\ufeff" + _json())
    assert result.text == _json()
    assert result.applied is True
    assert "bom" in result.reasons


def test_strips_surrounding_whitespace() -> None:
    result = normalize_payload("\n\t  " + _json() + "  \n")
    assert result.text == _json()
    assert result.applied is True
    assert "whitespace" in result.reasons


def test_unwraps_backtick_json_fence() -> None:
    result = normalize_payload(f"```json\n{_json()}\n```")
    assert result.text == _json()
    assert result.applied is True
    assert "fence" in result.reasons
    assert result.looks_like_object is True


def test_unwraps_tilde_fence() -> None:
    result = normalize_payload(f"~~~json\n{_json()}\n~~~")
    assert result.looks_like_object is True
    assert "fence" in result.reasons


def test_extracts_exactly_one_object_from_prose() -> None:
    result = normalize_payload(f"Sure, here it is:\n{_json()}\nLet me know.")
    assert result.text == _json()
    assert result.applied is True
    assert "prose_extracted" in result.reasons
    assert result.looks_like_object is True


def test_ignores_braces_inside_strings() -> None:
    payload = {"question_text": "What does {this} mean?"}
    result = normalize_payload(f"Here: {json.dumps(payload)} -- done")
    assert result.looks_like_object is True
    assert json.loads(result.text) == payload


@pytest.mark.parametrize("raw", ["", "   \n\t", "no json here", "{not valid json}"])
def test_blank_or_unparseable_is_not_an_object(raw: str) -> None:
    result = normalize_payload(raw)
    assert result.looks_like_object is False


def test_two_top_level_objects_stay_malformed() -> None:
    result = normalize_payload(f"{_json()} {_json()}")
    assert result.looks_like_object is False
    assert "multiple_objects" in result.reasons


def test_array_of_objects_is_not_treated_as_one_object() -> None:
    result = normalize_payload(f"[{_json()}, {_json()}]")
    assert result.looks_like_object is False


def test_fence_precedes_prose_extraction() -> None:
    result = normalize_payload(f"  ```json\n{_json()}\n```  ")
    assert result.text == _json()
    assert "fence" in result.reasons
    assert "prose_extracted" not in result.reasons
