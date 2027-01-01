"""Constants and builders shared by the calibration authoring-kit tests."""

from __future__ import annotations

import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
REAL_SET = REPO_ROOT / "calibration" / "fixtures" / "url_shortener"
REAL_TIME_CHAT_SET = REPO_ROOT / "calibration" / "fixtures" / "real-time-chat"
DISTRIBUTED_LOCK_SERVICE_SET = (
    REPO_ROOT / "calibration" / "fixtures" / "distributed-lock-service"
)
EXAMPLE = REPO_ROOT / "docs" / "walkthrough" / "example.md"
GOLDEN = REPO_ROOT / "backend" / "tests" / "golden" / "example.design_context.v1.json"

STRONG_EXPECTATIONS = """\
# Expectations — us_strong

## Fixture

| field | value |
| --- | --- |
| fixture_id | us_strong |
| class | strong |

## Criterion: scope.requirement_focus

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - requirement:FR1
  - nfr:NFR1
- must_not_claim:
  - The candidate defined what a click is.
- rationale: The requirements are focused and NFR1 carries a numeric target.
"""


def example_text() -> str:
    return EXAMPLE.read_text(encoding="utf-8")


def make_authored_set(
    destination: Path,
    *,
    fixture_id: str = "us_strong",
    fixture_text: str | None = None,
    expectations_text: str | None = None,
) -> Path:
    set_dir = destination / "url_shortener"
    set_dir.mkdir(parents=True, exist_ok=True)
    # Keep the authored-set tests isolated from the real fixture content, which
    # is validated as a whole by test_repository_fixture_directory_passes_the_ci_check.
    shutil.copy2(REAL_SET / "manifest.md", set_dir / "manifest.md")
    fixture_dir = set_dir / fixture_id
    fixture_dir.mkdir(exist_ok=True)
    (fixture_dir / "fixture.md").write_text(
        fixture_text if fixture_text is not None else example_text(),
        encoding="utf-8",
    )
    (fixture_dir / "expectations.md").write_text(
        expectations_text if expectations_text is not None else STRONG_EXPECTATIONS,
        encoding="utf-8",
    )
    return set_dir
