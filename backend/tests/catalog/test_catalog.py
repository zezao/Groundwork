"""Problem catalog: loading, validation, and public API (spec §14)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from httpx import AsyncClient
from pydantic import ValidationError

from groundwork.catalog import UnknownPinnedProblemError, get_problem_for_pins
from groundwork.catalog.profile import (
    PROFILE_SCHEMA_VERSION,
    CatalogValidationError,
    parse_problem_profile,
)
from groundwork.catalog.service import DATA_DIR, get_problem, list_problems
from groundwork.deep_dives.context import declared_quantities
from groundwork.deep_dives.validation import extract_quantities

PAYLOAD_PATH = DATA_DIR / "url_shortener.json"
REAL_TIME_CHAT_PAYLOAD_PATH = DATA_DIR / "real_time_chat.json"
DISTRIBUTED_LOCK_SERVICE_PAYLOAD_PATH = (
    DATA_DIR / "distributed_lock_service.json"
)

PUBLIC_CATALOG_FIELDS = {
    "id",
    "title",
    "difficulty",
    "public_prompt",
    "problem_version",
    "knowledge_profile_id",
    "knowledge_profile_version",
    "rubric_id",
    "rubric_version",
    "interviewer_profile_id",
    "interviewer_profile_version",
}


def _payload(path: Path = PAYLOAD_PATH) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def test_bundled_catalog_contains_url_shortener() -> None:
    profile = get_problem("url-shortener")
    assert profile.title == "URL Shortener"
    assert profile.difficulty.value == "easy"
    assert profile.rubric_id == "url-shortener-rubric"
    assert profile.rubric_version == "2.0-draft"
    assert len(profile.concerns) == 5
    assert len(profile.rubric_criteria) == 11
    assert {scenario.id for scenario in profile.stress_scenarios} == {
        "SS_HOT_LINK",
        "SS_CLICK_SURGE",
        "SS_LINK_CREATION_SURGE",
    }


def test_bundled_catalog_contains_real_time_chat() -> None:
    profile = get_problem("real-time-chat")
    assert profile.title == "Real-Time Chat"
    assert profile.difficulty.value == "medium"
    assert profile.problem_version == "1.0-draft"
    assert profile.knowledge_profile_id == "real-time-chat-kp"
    assert profile.knowledge_profile_version == "1.0-draft"
    assert profile.rubric_id == "real-time-chat-rubric"
    assert profile.rubric_version == "2.0-draft"
    assert profile.interviewer_profile_id == "standard"
    assert profile.interviewer_profile_version == "1"
    assert len(profile.concerns) == 6
    assert len(profile.rubric_criteria) == 12
    assert {scenario.id for scenario in profile.stress_scenarios} == {
        "SS_LARGE_CHANNEL",
        "SS_HOT_CHANNEL",
        "SS_RECONNECT_STORM",
    }
    assert [section.key for section in profile.reference_solution.sections] == [
        "identifiers_and_ordering",
        "storage_and_retention",
        "send_path",
        "delivery_path",
        "presence_and_history",
        "availability_and_failure_handling",
        "capacity",
    ]


def test_bundled_catalog_contains_distributed_lock_service() -> None:
    profile = get_problem("distributed-lock-service")
    assert profile.title == "Distributed Lock Service"
    assert profile.difficulty.value == "hard"
    assert profile.problem_version == "1.0-draft"
    assert profile.knowledge_profile_id == "distributed-lock-service-kp"
    assert profile.knowledge_profile_version == "1.0-draft"
    assert profile.rubric_id == "distributed-lock-service-rubric"
    assert profile.rubric_version == "2.0-draft"
    assert profile.interviewer_profile_id == "standard"
    assert profile.interviewer_profile_version == "1"
    assert len(profile.concerns) == 6
    assert len(profile.rubric_criteria) == 13
    assert {scenario.id for scenario in profile.stress_scenarios} == {
        "SS_LONG_PAUSE",
        "SS_HOT_LOCK",
        "SS_ACQUIRE_SURGE",
    }
    assert [section.key for section in profile.reference_solution.sections] == [
        "lock_model",
        "fencing",
        "coordination",
        "client_protocol",
        "failure_handling",
        "scaling",
        "capacity",
    ]
    assert [entry.fixture_id for entry in profile.calibration_manifest] == [
        "dls_strong",
        "dls_mediocre",
        "dls_broken",
        "dls_unconventional",
        "dls_adversarial",
    ]
    assert [
        entry.fixture_id for entry in profile.calibration_manifest if entry.held_out
    ] == ["dls_adversarial"]


def test_archived_rubric_versions_resolve_for_pinned_sessions() -> None:
    for problem_id, knowledge_profile_id, rubric_id, criteria_count in [
        ("url-shortener", "url-shortener-kp", "url-shortener-rubric", 11),
        ("real-time-chat", "real-time-chat-kp", "real-time-chat-rubric", 12),
    ]:
        profile = get_problem_for_pins(
            problem_id=problem_id,
            problem_version="1.0-draft",
            knowledge_profile_id=knowledge_profile_id,
            knowledge_profile_version="1.0-draft",
            rubric_id=rubric_id,
            rubric_version="1.0-draft",
        )
        assert profile.rubric_version == "1.0-draft"
        assert len(profile.rubric_criteria) == criteria_count

    with pytest.raises(UnknownPinnedProblemError):
        get_problem_for_pins(
            problem_id="url-shortener",
            problem_version="1.0-draft",
            knowledge_profile_id="url-shortener-kp",
            knowledge_profile_version="1.0-draft",
            rubric_id="url-shortener-rubric",
            rubric_version="0.0-unknown",
        )


def test_profile_rejects_a_stress_scenario_below_its_multiplier() -> None:
    payload = _payload()
    scenarios = payload["stress_scenarios"]
    assert isinstance(scenarios, list)
    scenarios[0]["stressed_value"] = 100  # baseline 50 * declared 10x = 500

    with pytest.raises(CatalogValidationError) as error:
        parse_problem_profile(payload)
    assert "does not exceed baseline" in str(error.value)


def test_real_time_chat_rejects_a_scenario_below_its_multiplier() -> None:
    payload = _payload(REAL_TIME_CHAT_PAYLOAD_PATH)
    scenarios = payload["stress_scenarios"]
    assert isinstance(scenarios, list)
    scenarios[0]["stressed_value"] = 50_000  # baseline 10000 * declared 10x = 100000

    with pytest.raises(CatalogValidationError) as error:
        parse_problem_profile(payload)
    assert "SS_LARGE_CHANNEL" in str(error.value)
    assert "does not exceed baseline" in str(error.value)


def test_distributed_lock_service_rejects_a_scenario_below_its_multiplier() -> None:
    payload = _payload(DISTRIBUTED_LOCK_SERVICE_PAYLOAD_PATH)
    scenarios = payload["stress_scenarios"]
    assert isinstance(scenarios, list)
    scenarios[0]["stressed_value"] = 200  # baseline 30 * declared 10x = 300

    with pytest.raises(CatalogValidationError) as error:
        parse_problem_profile(payload)
    assert "SS_LONG_PAUSE" in str(error.value)
    assert "does not exceed baseline" in str(error.value)


def test_every_bundled_numeric_fact_and_stress_scenario_is_declared() -> None:
    for profile in list_problems():
        declared = set(declared_quantities(profile))
        for fact in profile.facts:
            if fact.value is None:
                continue
            quantities = extract_quantities(f"{fact.value} {fact.unit}")
            assert quantities, f"{profile.problem_id} {fact.id} has no extractable quantity"
            assert set(quantities) <= declared, (
                f"{profile.problem_id} {fact.id} is missing from declared quantities"
            )
        for scenario in profile.stress_scenarios:
            quantities = extract_quantities(
                f"{scenario.stressed_value} {scenario.unit}"
            )
            assert quantities, (
                f"{profile.problem_id} {scenario.id} has no extractable quantity"
            )
            assert set(quantities) <= declared, (
                f"{profile.problem_id} {scenario.id} is missing from declared quantities"
            )


def test_profile_rejects_a_numeric_fact_without_a_unit() -> None:
    payload = _payload(REAL_TIME_CHAT_PAYLOAD_PATH)
    facts = payload["facts"]
    assert isinstance(facts, list)
    fact = next(item for item in facts if item["id"] == "F_CHANNEL_MAX_MEMBERS")
    del fact["unit"]

    with pytest.raises(ValidationError) as error:
        parse_problem_profile(payload)
    assert "value and unit must be set together" in str(error.value)


def test_profile_rejects_a_stress_scenario_with_a_mismatched_unit() -> None:
    payload = _payload(REAL_TIME_CHAT_PAYLOAD_PATH)
    scenarios = payload["stress_scenarios"]
    assert isinstance(scenarios, list)
    scenarios[1]["unit"] = "connections"  # SS_HOT_CHANNEL baseline unit is messages/s

    with pytest.raises(CatalogValidationError) as error:
        parse_problem_profile(payload)
    assert "does not match baseline unit" in str(error.value)


def test_profile_rejects_an_allowed_quantity_with_an_unknown_source() -> None:
    payload = _payload(REAL_TIME_CHAT_PAYLOAD_PATH)
    quantities = payload["allowed_quantities"]
    assert isinstance(quantities, list)
    quantities[0]["source_id"] = "F_DOES_NOT_EXIST"

    with pytest.raises(CatalogValidationError) as error:
        parse_problem_profile(payload)
    assert "allowed quantity references unknown source" in str(error.value)


def test_profile_rejects_a_rubric_criterion_not_covered_by_any_concern() -> None:
    payload = _payload(REAL_TIME_CHAT_PAYLOAD_PATH)
    criteria = payload["rubric_criteria"]
    assert isinstance(criteria, list)
    criteria.append(
        {
            "id": "arch.new_uncovered",
            "dimension": "Architecture, Real-Time Delivery & Trade-offs",
            "description": "A criterion no concern references.",
            "evidence_expected": "None.",
            "pass_looks_like": "Pass.",
            "partial_looks_like": "Partial.",
            "fail_looks_like": "Fail.",
        }
    )

    with pytest.raises(CatalogValidationError) as error:
        parse_problem_profile(payload)
    assert "arch.new_uncovered" in str(error.value)
    assert "is not covered by any concern" in str(error.value)


def test_bundled_profile_uses_schema_v2_reference_sections() -> None:
    profile = get_problem("url-shortener")
    assert PROFILE_SCHEMA_VERSION == 2
    assert profile.schema_version == PROFILE_SCHEMA_VERSION
    sections = profile.reference_solution.sections
    assert [section.key for section in sections] == [
        "key_generation",
        "storage",
        "write_path",
        "redirect_path",
        "analytics_path",
        "availability_and_failure_handling",
        "capacity",
    ]
    assert sections[0].title == "Key generation"
    assert "base62" in sections[0].content

    payload = _payload()
    assert set(payload["reference_solution"]) == {
        "requirements_restated",
        "sections",
        "alternatives",
        "strong_deep_dive",
    }


def test_real_time_chat_profile_uses_generic_reference_sections_and_manifest() -> None:
    payload = _payload(REAL_TIME_CHAT_PAYLOAD_PATH)
    profile = parse_problem_profile(payload)

    assert profile.problem_id == "real-time-chat"
    assert profile.schema_version == PROFILE_SCHEMA_VERSION
    contents = "\n".join(
        section.content for section in profile.reference_solution.sections
    )
    assert "Field note" not in contents
    assert "URL Shortener" not in contents
    assert set(payload["reference_solution"]) == {
        "requirements_restated",
        "sections",
        "alternatives",
        "strong_deep_dive",
    }
    assert [entry.fixture_id for entry in profile.calibration_manifest] == [
        "rtc_strong",
        "rtc_mediocre",
        "rtc_broken",
        "rtc_unconventional",
        "rtc_adversarial",
    ]
    held_out = [
        entry.fixture_id for entry in profile.calibration_manifest if entry.held_out
    ]
    assert held_out == ["rtc_adversarial"]
    assert all(
        "planned" not in (entry.notes or "").lower()
        for entry in profile.calibration_manifest
    )


def test_profile_rejects_unknown_fields() -> None:
    payload = _payload()
    payload["unexpected_field"] = True

    with pytest.raises(ValidationError):
        parse_problem_profile(payload)


def test_profile_rejects_unknown_reference_section_fields() -> None:
    payload = _payload()
    sections = payload["reference_solution"]["sections"]
    assert isinstance(sections, list)
    sections[0]["unexpected_field"] = True

    with pytest.raises(ValidationError):
        parse_problem_profile(payload)


def test_profile_rejects_directory_specific_reference_fields() -> None:
    payload = _payload()
    payload["reference_solution"]["redirect_path"] = "Legacy field"

    with pytest.raises(ValidationError):
        parse_problem_profile(payload)


@pytest.mark.parametrize("version", [1, 3])
def test_profile_rejects_unsupported_schema_versions(version: int) -> None:
    payload = _payload()
    payload["schema_version"] = version

    with pytest.raises(ValidationError) as error:
        parse_problem_profile(payload)
    assert "unsupported problem profile schema_version" in str(error.value)


def test_profile_defaults_to_the_current_schema_version() -> None:
    payload = _payload()
    del payload["schema_version"]

    profile = parse_problem_profile(payload)
    assert profile.schema_version == PROFILE_SCHEMA_VERSION


def test_profile_rejects_duplicate_reference_section_keys() -> None:
    payload = _payload()
    sections = payload["reference_solution"]["sections"]
    assert isinstance(sections, list)
    sections.append(dict(sections[0]))

    with pytest.raises(CatalogValidationError) as error:
        parse_problem_profile(payload)
    assert "duplicate reference solution section key" in str(error.value)


def test_profile_requires_at_least_one_reference_section() -> None:
    payload = _payload()
    payload["reference_solution"]["sections"] = []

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
    assert [item["id"] for item in payload] == [
        "distributed-lock-service",
        "real-time-chat",
        "url-shortener",
    ]
    assert all(set(item) == PUBLIC_CATALOG_FIELDS for item in payload)
    assert payload[0]["public_prompt"].startswith(
        "Design a distributed lock service that lets many backend services"
    )
    assert payload[1]["public_prompt"].startswith(
        "Design a real-time chat service where users can join channels"
    )
    assert payload[2]["public_prompt"].startswith(
        "Design a service that turns long URLs"
    )
    for item in payload:
        for private_field in (
            "facts",
            "unspecified_areas",
            "stress_scenarios",
            "concerns",
            "rubric_criteria",
            "allowed_quantities",
            "reference_solution",
            "calibration_manifest",
            "source_draft",
        ):
            assert private_field not in item

    detail = await api_client.get("/api/catalog/problems/url-shortener")
    assert detail.status_code == 200
    body = detail.json()
    assert body["problem_version"] == "1.0-draft"
    assert body["knowledge_profile_id"] == "url-shortener-kp"

    text = detail.text
    assert "Short codes are exactly 7 characters" not in text
    assert "reference_solution" not in text
    assert "SS_HOT_LINK" not in text

    chat_detail = await api_client.get("/api/catalog/problems/real-time-chat")
    assert chat_detail.status_code == 200
    chat_body = chat_detail.json()
    assert set(chat_body) == PUBLIC_CATALOG_FIELDS
    assert chat_body["id"] == "real-time-chat"
    assert chat_body["title"] == "Real-Time Chat"
    assert chat_body["difficulty"] == "medium"
    assert chat_body["problem_version"] == "1.0-draft"
    assert chat_body["knowledge_profile_id"] == "real-time-chat-kp"
    assert chat_body["knowledge_profile_version"] == "1.0-draft"
    assert chat_body["rubric_id"] == "real-time-chat-rubric"
    assert chat_body["rubric_version"] == "2.0-draft"
    chat_text = chat_detail.text
    assert "Messages are UTF-8 text only" not in chat_text
    assert "SS_LARGE_CHANNEL" not in chat_text
    assert "arch.fanout_scaling" not in chat_text
    assert "reference_solution" not in chat_text

    lock_detail = await api_client.get(
        "/api/catalog/problems/distributed-lock-service"
    )
    assert lock_detail.status_code == 200
    lock_body = lock_detail.json()
    assert set(lock_body) == PUBLIC_CATALOG_FIELDS
    assert lock_body["id"] == "distributed-lock-service"
    assert lock_body["title"] == "Distributed Lock Service"
    assert lock_body["difficulty"] == "hard"
    assert lock_body["problem_version"] == "1.0-draft"
    assert lock_body["knowledge_profile_id"] == "distributed-lock-service-kp"
    assert lock_body["knowledge_profile_version"] == "1.0-draft"
    assert lock_body["rubric_id"] == "distributed-lock-service-rubric"
    assert lock_body["rubric_version"] == "2.0-draft"
    lock_text = lock_detail.text
    assert "Protecting the guarded data matters most" not in lock_text
    assert "SS_LONG_PAUSE" not in lock_text
    assert "arch.safety_fencing" not in lock_text
    assert "reference_solution" not in lock_text


async def test_catalog_unknown_problem_is_structured_404(
    api_client: AsyncClient,
) -> None:
    response = await api_client.get("/api/catalog/problems/does-not-exist")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "catalog.problem_not_found"


def test_catalog_data_file_is_versioned_application_data() -> None:
    for path in (
        PAYLOAD_PATH,
        REAL_TIME_CHAT_PAYLOAD_PATH,
        DISTRIBUTED_LOCK_SERVICE_PAYLOAD_PATH,
    ):
        assert Path(path).is_file()
        assert Path(path).parent.name == "data"
