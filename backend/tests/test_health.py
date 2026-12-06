"""Health endpoint contract: liveness only, no sensitive configuration."""

from httpx import ASGITransport, AsyncClient

from groundwork.config import AppSettings
from groundwork.main import create_app


async def _get_health(settings: AppSettings) -> tuple[int, str, dict[str, object]]:
    app = create_app(settings)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/health")
    return response.status_code, response.text, response.json()


async def test_health_reports_liveness_only(app_settings: AppSettings) -> None:
    status, body, payload = await _get_health(app_settings)
    assert status == 200
    assert payload == {"status": "ok"}

    lowered = body.lower()
    for forbidden in ("data_dir", "secrets", "database", "provider", "model", "api_key"):
        assert forbidden not in lowered


async def test_health_does_not_reflect_configured_paths(app_settings: AppSettings) -> None:
    _, body, _ = await _get_health(app_settings)
    assert str(app_settings.data_dir) not in body
    assert str(app_settings.secrets_dir) not in body
