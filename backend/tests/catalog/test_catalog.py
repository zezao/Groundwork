"""URL Shortener catalog: loading, validation, and public API (spec §14)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from httpx import AsyncClient
from pydantic import ValidationError

from groundwork.catalog.profile import (
    CatalogValidationError,
    parse_problem_profile,
)
from groundwork.catalog.service import DATA_DIR, get_problem

PAYLOAD_PATH = DATA_DIR / "url_shortener.json"


def _payload() -> dict[str, object]:
    return json.loads(PAYLOAD_PATH.read_text(encoding="utf-8"))


def test_bundled_catalog_contains_url_shortener() -> None:
    profile = get_problem("url-shortener")
    assert profile.title == "URL Shortener"
    assert profile.difficulty.value == "easy"
    assert len(profile.concerns) == 5
    assert len(profile.rubric_criteria) == 11
    assert {scenario.id for scenario in profile.stress_scenarios} == {
        "SS_HOT_LINK",
        "SS_CLICK_SURGE",
        "SS_LINK_CREATION_SURGE",
    }


def test_profile_rejects_a_stress_scenario_below_its_multiplier() -> None:
    payload = _payload()
    scenarios = payload["stress_scenarios"]
    assert isinstance(scenarios, list)
    scenarios[0]["stressed_value"] = 100  # baseline 50 * declared 10x = 500

    with pytest.raises(CatalogValidationError) as error:
        parse_problem_profile(payload)
    assert "does not exceed baseline" in str(error.value)


def test_profile_rejects_unknown_fields() -> None:
    payload = _payload()
    payload["unexpected_field"] = True

    with pytest.raises(ValidationError):
        parse_problem_profile(payload)


def test_profile_rejects_duplicate_concern_ids() -> None:
    payload = _payload()
    concerns = payload["concerns"]
    assert isinstance(concerns, list)
    concerns.append(dict(concerns[0]))

    with pytest.raises(CatalogValidationError) as error:
        parse_problem_profile(payload)
    assert "duplicate concern id" in str(error.value)


async def test_catalog_endpoints_expose_only_public_problem_content(
    api_client: AsyncClient,
) -> None:
    listing = await api_client.get("/api/catalog/problems")
    assert listing.status_code == 200
    payload = listing.json()
    assert [item["id"] for item in payload] == ["url-shortener"]
    assert payload[0]["public_prompt"].startswith("Design a service that turns long URLs")
    assert "facts" not in payload[0]
    assert "reference_solution" not in payload[0]

    detail = await api_client.get("/api/catalog/problems/url-shortener")
    assert detail.status_code == 200
    body = detail.json()
    assert body["problem_version"] == "1.0-draft"
    assert body["knowledge_profile_id"] == "url-shortener-kp"

    text = detail.text
    assert "Short codes are exactly 7 characters" not in text
    assert "reference_solution" not in text
    assert "SS_HOT_LINK" not in text


async def test_catalog_unknown_problem_is_structured_404(
    api_client: AsyncClient,
) -> None:
    response = await api_client.get("/api/catalog/problems/does-not-exist")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "catalog.problem_not_found"


def test_catalog_data_file_is_versioned_application_data() -> None:
    path = Path(PAYLOAD_PATH)
    assert path.is_file()
    assert path.parent.name == "data"
