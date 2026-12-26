"""Session lifecycle, Phase 1-2 persistence, gates, and idempotency."""

from __future__ import annotations

from typing import Any

from httpx import AsyncClient

from groundwork.contracts import (
    FunctionalRequirement,
    NonFunctionalRequirement,
    Priority,
    SnapshotArtifacts,
)
from groundwork.sessions.gates import evaluate_gates


def _phase1_artifacts() -> dict[str, Any]:
    return {
        "functional_requirements": [
            {
                "id": "fr_create",
                "priority": "P0",
                "text": "Users can create a short link from a long URL.",
            },
            {
                "id": "fr_redirect",
                "priority": "P0",
                "text": "Visitors are redirected to the original URL.",
            },
        ],
        "non_functional_requirements": [
            {
                "id": "nfr_latency",
                "text": "p99 redirect latency stays under 100 ms.",
            }
        ],
    }


def _phase2_artifacts() -> dict[str, Any]:
    return {
        "entities": [
            {
                "id": "link",
                "name": "Link",
                "fields": [{"name": "code", "type": "string"}],
            }
        ],
        "api_operations": [
            {
                "id": "api_post_links",
                "interface_type": "rest",
                "method": "POST",
                "path_or_name": "/links",
                "supports_requirement_ids": ["fr_create"],
            }
        ],
    }


def _combined() -> dict[str, Any]:
    return {**_phase1_artifacts(), **_phase2_artifacts()}


async def _create(client: AsyncClient, key: str | None = None) -> dict[str, Any]:
    headers = {"Idempotency-Key": key} if key else {}
    response = await client.post(
        "/api/sessions", json={"problem_id": "url-shortener"}, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _save(
    client: AsyncClient,
    session_id: str,
    artifacts: dict[str, Any],
    key: str | None = None,
    expected_revision: int | None = None,
) -> Any:
    body: dict[str, Any] = {"artifacts": artifacts}
    if expected_revision is not None:
        body["expected_revision"] = expected_revision
    headers = {"Idempotency-Key": key} if key else {}
    return await client.put(
        f"/api/sessions/{session_id}/artifacts", json=body, headers=headers
    )


async def test_create_session_pins_catalog_versions(api_client: AsyncClient) -> None:
    body = await _create(api_client)

    assert body["problem_id"] == "url-shortener"
    assert body["versions"]["problem"] == {
        "id": "url-shortener",
        "version": "1.0-draft",
    }
    assert body["versions"]["knowledge_profile"] == {
        "id": "url-shortener-kp",
        "version": "1.0-draft",
    }
    assert body["versions"]["rubric"] == {
        "id": "url-shortener-rubric",
        "version": "1.0-draft",
    }
    assert body["versions"]["interviewer_profile"] == {
        "id": "standard",
        "version": "1",
    }
    assert body["current_phase"] == 1
    assert body["unlocked_phase"] == 1
    assert body["revision"] == 0
    assert body["artifacts"]["functional_requirements"] == []
    assert body["gates"]["phase_1"]["passed"] is False
    assert body["gates"]["phase_2"]["passed"] is False


async def test_create_session_defaults_to_url_shortener(api_client: AsyncClient) -> None:
    response = await api_client.post("/api/sessions", json={})
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["problem_id"] == "url-shortener"
    assert body["versions"]["rubric"] == {
        "id": "url-shortener-rubric",
        "version": "1.0-draft",
    }


async def test_create_session_pins_real_time_chat_versions(
    api_client: AsyncClient,
) -> None:
    response = await api_client.post(
        "/api/sessions", json={"problem_id": "real-time-chat"}
    )
    assert response.status_code == 201, response.text
    body = response.json()

    assert body["problem_id"] == "real-time-chat"
    assert body["versions"]["problem"] == {
        "id": "real-time-chat",
        "version": "1.0-draft",
    }
    assert body["versions"]["knowledge_profile"] == {
        "id": "real-time-chat-kp",
        "version": "1.0-draft",
    }
    assert body["versions"]["rubric"] == {
        "id": "real-time-chat-rubric",
        "version": "1.0-draft",
    }
    assert body["versions"]["interviewer_profile"] == {
        "id": "standard",
        "version": "1",
    }
    assert body["current_phase"] == 1
    assert body["revision"] == 0

    listing = await api_client.get("/api/sessions")
    assert listing.status_code == 200
    summary = next(item for item in listing.json() if item["id"] == body["id"])
    assert summary["problem_id"] == "real-time-chat"
    assert summary["title"] == "Real-Time Chat"
    assert summary["difficulty"] == "medium"


async def test_create_session_rejects_unknown_problem_and_fields(
    api_client: AsyncClient,
) -> None:
    unknown = await api_client.post("/api/sessions", json={"problem_id": "nope"})
    assert unknown.status_code == 404
    assert unknown.json()["detail"]["code"] == "catalog.problem_not_found"

    extra = await api_client.post(
        "/api/sessions", json={"problem_id": "url-shortener", "unexpected": 1}
    )
    assert extra.status_code == 422


async def test_create_session_is_idempotent(api_client: AsyncClient) -> None:
    first = await _create(api_client, key="create-1")
    second = await _create(api_client, key="create-1")
    assert first["id"] == second["id"]

    listing = await api_client.get("/api/sessions")
    assert listing.status_code == 200
    assert len(listing.json()) == 1


async def test_get_and_list_sessions(api_client: AsyncClient) -> None:
    created = await _create(api_client)

    fetched = await api_client.get(f"/api/sessions/{created['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == created["id"]

    listing = await api_client.get("/api/sessions")
    assert listing.json()[0]["id"] == created["id"]
    assert listing.json()[0]["title"] == "URL Shortener"
    assert listing.json()[0]["difficulty"] == "easy"

    missing = await api_client.get("/api/sessions/missing")
    assert missing.status_code == 404
    assert missing.json()["detail"]["code"] == "session.not_found"


async def test_save_persists_artifacts_and_unlocks_phase_2(
    api_client: AsyncClient,
) -> None:
    created = await _create(api_client)

    response = await _save(api_client, created["id"], _phase1_artifacts())
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["revision"] == 1
    assert body["gates"]["phase_1"]["passed"] is True
    assert body["gates"]["phase_2"]["passed"] is False
    assert body["unlocked_phase"] == 2

    fetched = await api_client.get(f"/api/sessions/{created['id']}")
    assert (
        fetched.json()["artifacts"]["functional_requirements"][0]["id"] == "fr_create"
    )

    gates = await api_client.get(f"/api/sessions/{created['id']}/gates")
    assert gates.status_code == 200
    assert gates.json()["phase_1"]["passed"] is True


async def test_save_replay_is_idempotent_and_conflicts_are_rejected(
    api_client: AsyncClient,
) -> None:
    created = await _create(api_client)

    first = await _save(
        api_client, created["id"], _phase1_artifacts(), key="save-1"
    )
    assert first.status_code == 200
    second = await _save(
        api_client, created["id"], _phase1_artifacts(), key="save-1"
    )
    assert second.status_code == 200
    assert second.json() == first.json()

    fetched = await api_client.get(f"/api/sessions/{created['id']}")
    assert fetched.json()["revision"] == 1

    reused = await _save(
        api_client, created["id"], _combined(), key="save-1"
    )
    assert reused.status_code == 409
    assert reused.json()["detail"]["code"] == "session.idempotency_conflict"


async def test_save_detects_a_lost_update(api_client: AsyncClient) -> None:
    created = await _create(api_client)
    await _save(api_client, created["id"], _phase1_artifacts())

    stale = await _save(
        api_client, created["id"], _combined(), expected_revision=0
    )
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "session.revision_conflict"
    assert stale.json()["detail"]["current_revision"] == 1


async def test_save_rejects_unknown_references_and_fields(
    api_client: AsyncClient,
) -> None:
    created = await _create(api_client)

    artifacts = _combined()
    artifacts["api_operations"][0]["supports_requirement_ids"] = ["fr_missing"]
    dangling = await _save(api_client, created["id"], artifacts)
    assert dangling.status_code == 422
    detail = dangling.json()["detail"]
    assert detail["code"] == "session.invalid_artifacts"
    assert detail["issues"][0]["code"] == "artifacts.unknown_supported_requirement"

    artifacts = _phase1_artifacts()
    artifacts["functional_requirements"][0]["unexpected"] = "x"
    unknown_field = await _save(api_client, created["id"], artifacts)
    assert unknown_field.status_code == 422


async def test_save_rejects_a_relationship_to_an_unknown_entity(
    api_client: AsyncClient,
) -> None:
    created = await _create(api_client)
    artifacts = _combined()
    artifacts["entities"][0]["relationships"] = [
        {"target_entity_id": "missing", "cardinality": "1:N"}
    ]

    response = await _save(api_client, created["id"], artifacts)
    assert response.status_code == 422
    codes = {issue["code"] for issue in response.json()["detail"]["issues"]}
    assert "artifacts.unknown_relationship_target" in codes


async def test_phase_navigation_is_gated_and_backward_is_always_allowed(
    api_client: AsyncClient,
) -> None:
    created = await _create(api_client)

    blocked = await api_client.patch(
        f"/api/sessions/{created['id']}/phase", json={"phase": 2}
    )
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "session.phase_blocked"

    await _save(api_client, created["id"], _phase1_artifacts())
    forward = await api_client.patch(
        f"/api/sessions/{created['id']}/phase", json={"phase": 2}
    )
    assert forward.status_code == 200
    assert forward.json()["current_phase"] == 2

    still_blocked = await api_client.patch(
        f"/api/sessions/{created['id']}/phase", json={"phase": 3}
    )
    assert still_blocked.status_code == 409
    assert still_blocked.json()["detail"]["code"] == "session.phase_blocked"

    await _save(api_client, created["id"], _combined())
    unlocked = await api_client.patch(
        f"/api/sessions/{created['id']}/phase", json={"phase": 3}
    )
    assert unlocked.status_code == 200
    assert unlocked.json()["current_phase"] == 3
    assert unlocked.json()["unlocked_phase"] == 3

    backward = await api_client.patch(
        f"/api/sessions/{created['id']}/phase", json={"phase": 1}
    )
    assert backward.status_code == 200
    assert backward.json()["current_phase"] == 1

    phase_four = await api_client.patch(
        f"/api/sessions/{created['id']}/phase", json={"phase": 4}
    )
    assert phase_four.status_code == 409
    assert phase_four.json()["detail"]["code"] == "session.phase_not_available"


def _artifact_set(
    *,
    nfrs: list[NonFunctionalRequirement] | None = None,
    entities: list[dict[str, Any]] | None = None,
    operations: list[dict[str, Any]] | None = None,
) -> SnapshotArtifacts:
    return SnapshotArtifacts.model_validate(
        {
            "functional_requirements": [
                {"id": "fr_a", "priority": "P0", "text": "Create a link."},
                {"id": "fr_b", "priority": "P1", "text": "Redirect a link."},
            ],
            "non_functional_requirements": [
                nfr.model_dump(mode="json") for nfr in (nfrs or [])
            ],
            "entities": entities or [],
            "api_operations": operations or [],
        }
    )


def test_phase_1_numeric_target_uses_the_shared_lexical_rule() -> None:
    digit_in_text = _artifact_set(
        nfrs=[NonFunctionalRequirement(id="n1", text="p99 latency must be low")]
    )
    assert evaluate_gates(digit_in_text).phase_1.passed is True

    zero_threshold = _artifact_set(
        nfrs=[NonFunctionalRequirement(id="n1", text="no digits", threshold="0")]
    )
    assert evaluate_gates(zero_threshold).phase_1.passed is True

    word_number = _artifact_set(
        nfrs=[NonFunctionalRequirement(id="n1", text="five minutes lag")]
    )
    gate = evaluate_gates(word_number).phase_1
    assert gate.passed is False
    assert gate.issues[0].code == "phase_1.numeric_nfr_target"
    assert "write a number" in gate.issues[0].message


def test_phase_1_requires_two_functional_requirements() -> None:
    artifacts = SnapshotArtifacts.model_validate(
        {
            "functional_requirements": [
                {"id": "fr_a", "priority": "P0", "text": "Create a link."}
            ],
            "non_functional_requirements": [
                {"id": "n1", "text": "p99 latency under 100 ms"}
            ],
        }
    )
    gate = evaluate_gates(artifacts).phase_1
    assert gate.passed is False
    assert gate.issues[0].code == "phase_1.functional_requirements"


def test_phase_2_requires_an_entity_and_a_rest_method() -> None:
    without_method = _artifact_set(
        nfrs=[NonFunctionalRequirement(id="n1", text="p99 under 100 ms")],
        entities=[{"id": "link", "name": "Link"}],
        operations=[
            {
                "id": "api_create",
                "interface_type": "rest",
                "path_or_name": "/links",
            }
        ],
    )
    gate = evaluate_gates(without_method).phase_2
    assert gate.passed is False
    assert gate.issues[0].code == "phase_2.api_operation"

    with_method = _artifact_set(
        nfrs=[NonFunctionalRequirement(id="n1", text="p99 under 100 ms")],
        entities=[{"id": "link", "name": "Link"}],
        operations=[
            {
                "id": "api_create",
                "interface_type": "rest",
                "method": "POST",
                "path_or_name": "/links",
            }
        ],
    )
    assert evaluate_gates(with_method).phase_2.passed is True


def test_priority_values_come_from_the_frozen_contract() -> None:
    assert Priority.P0.value == "P0"
    assert (
        FunctionalRequirement(
            id="fr_a", priority=Priority.P0, text="Create a link."
        ).priority
        is Priority.P0
    )
