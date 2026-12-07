"""The ``calibration`` console command is the user-facing entry point."""

from __future__ import annotations

from pathlib import Path

from helpers import EXAMPLE, make_authored_set

from groundwork.calibration.cli import main


def test_cli_validate_convert_and_check(tmp_path: Path):
    set_dir = make_authored_set(tmp_path)

    assert main(["validate", str(set_dir)]) == 0
    assert main(["convert", str(set_dir), "--out", str(tmp_path / "out")]) == 0
    assert (
        tmp_path / "out" / "url-shortener" / "us_strong.snapshot.json"
    ).is_file()
    assert main(["check", str(set_dir), "--out", str(tmp_path / "check")]) == 0


def test_cli_validate_fails_on_an_invalid_fixture(tmp_path: Path):
    set_dir = make_authored_set(
        tmp_path,
        fixture_text=EXAMPLE.read_text(encoding="utf-8").replace(
            "### Assumptions", "### Renamed assumptions"
        ),
    )
    assert main(["validate", str(set_dir)]) == 1
