"""The CI check converts offline, fails on bad fixtures, and never reads held-out data."""

from __future__ import annotations

import socket
from pathlib import Path

import pytest
from helpers import (
    DISTRIBUTED_LOCK_SERVICE_SET,
    EXAMPLE,
    REAL_SET,
    REAL_TIME_CHAT_SET,
    make_authored_set,
)

from groundwork.calibration import (
    check_sets,
    no_network,
)
from groundwork.contracts import RevisionSnapshot


def test_repository_fixture_directory_passes_the_ci_check(tmp_path: Path):
    # This is the directory CI validates. It passes while the board is still
    # authoring (missing non-held-out fixtures are warnings), and it fails as
    # soon as an authored fixture, expectation, or leaked held-out directory is
    # invalid.
    result = check_sets(REAL_SET, tmp_path / "generated")
    assert result.ok, "\n".join(issue.render() for issue in result.issues)
    assert result.sets == [REAL_SET]


def test_all_repository_fixture_sets_pass_the_ci_check_offline(tmp_path: Path):
    result = check_sets(REAL_SET.parent, tmp_path / "generated")
    assert result.ok, "\n".join(issue.render() for issue in result.issues)
    assert set(result.sets) == {
        REAL_SET,
        REAL_TIME_CHAT_SET,
        DISTRIBUTED_LOCK_SERVICE_SET,
    }
    assert len(result.converted) == 9
    destinations = {path.parent.name for path in result.converted}
    assert destinations == {
        "url-shortener",
        "real-time-chat",
        "distributed-lock-service",
    }
    assert any(
        issue.code == "fixture.not_authored_yet"
        and DISTRIBUTED_LOCK_SERVICE_SET in issue.path.parents
        for issue in result.issues
    )
    for destination in result.converted:
        RevisionSnapshot.model_validate_json(
            destination.read_text(encoding="utf-8")
        )


def test_check_passes_on_a_valid_fixture_and_writes_snapshots(tmp_path: Path):
    set_dir = make_authored_set(tmp_path)
    out_dir = tmp_path / "generated"

    result = check_sets(set_dir, out_dir)

    assert result.ok, "\n".join(issue.render() for issue in result.issues)
    assert len(result.converted) == 1
    destination = out_dir / "url-shortener" / "us_strong.snapshot.json"
    assert destination.is_file()
    RevisionSnapshot.model_validate_json(destination.read_text(encoding="utf-8"))


def test_check_fails_on_an_invalid_fixture(tmp_path: Path):
    text = EXAMPLE.read_text(encoding="utf-8").replace(
        "### API operations", "### Renamed operations"
    )
    set_dir = make_authored_set(tmp_path, fixture_text=text)
    result = check_sets(set_dir, tmp_path / "generated")

    assert not result.ok
    assert any("API operations" in issue.message for issue in result.issues)
    assert result.converted == []


def test_check_does_not_read_a_held_out_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    set_dir = make_authored_set(tmp_path)
    leaked = set_dir / "us_adversarial"
    leaked.mkdir()
    (leaked / "fixture.md").write_text("do not read me", encoding="utf-8")

    original = Path.read_text

    def guarded(self: Path, *args: object, **kwargs: object) -> str:
        if "us_adversarial" in str(self):
            raise AssertionError("the check read a held-out fixture")
        return original(self, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(Path, "read_text", guarded)

    result = check_sets(set_dir, tmp_path / "generated")
    assert any(issue.code == "held_out.present" for issue in result.issues)


def test_calibration_kit_cannot_import_a_provider_stack():
    """The offline authoring kit stays provider-free (spec §10.11, §15).

    The interviewer conformance runner, the judge calibration runner, and the
    CLI command are the deliberate exceptions: spec §10.11 says the calibration
    module runs those suites through the real gateway. Those modules may use the
    application gateway, but they still must never import LiteLLM or a provider
    SDK directly.
    """

    calibration_dir = (
        REAL_SET.parents[2] / "backend" / "src" / "groundwork" / "calibration"
    )
    provider_facing = {"conformance.py", "judge_calibration.py", "cli.py"}
    for path in calibration_dir.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        if path.name in provider_facing:
            assert not _imports_provider_sdk(text), (
                f"{path.name} imports a provider SDK directly"
            )
            continue
        assert "llm_gateway" not in text, f"{path.name} imports the LLM gateway"
        assert "litellm" not in text.lower(), f"{path.name} mentions LiteLLM"


def _imports_provider_sdk(text: str) -> bool:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(("import litellm", "from litellm")):
            return True
    return False


def test_no_network_guard_blocks_connections():
    with no_network(), pytest.raises(RuntimeError, match="network access"):
        socket.create_connection(("example.com", 80))


def test_check_passes_inside_the_network_guard(tmp_path: Path):
    set_dir = make_authored_set(tmp_path)
    # check_sets installs the guard itself; a nested guard must not let a
    # real connection escape and must still complete the conversion.
    with no_network():
        result = check_sets(set_dir, tmp_path / "generated")
    assert result.ok, "\n".join(issue.render() for issue in result.issues)
