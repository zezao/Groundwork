"""Actionable validation errors for the calibration authoring kit.

Every message identifies the file, the line where one is available, a stable
machine-readable code, and a short hint that tells the author how to fix the
problem. The CLI renders these verbatim so a board member never has to read a
Python traceback to find a typo in a fixture.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

Severity = Literal["error", "warning"]


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    message: str
    severity: Severity = "error"
    path: Path | None = None
    line: int | None = None
    hint: str | None = None

    def render(self) -> str:
        location = str(self.path) if self.path is not None else "<unknown>"
        if self.line is not None:
            location = f"{location}:{self.line}"
        rendered = f"{location}: {self.severity}[{self.code}]: {self.message}"
        if self.hint:
            rendered = f"{rendered} ({self.hint})"
        return rendered


class CalibrationInputError(Exception):
    """Raised when a manifest, fixture, or expectation file cannot be parsed."""

    def __init__(self, issues: list[ValidationIssue]) -> None:
        self.issues = list(issues)
        super().__init__(self._summary())

    def _summary(self) -> str:
        errors = [issue for issue in self.issues if issue.severity == "error"]
        first = errors[0] if errors else (self.issues[0] if self.issues else None)
        if first is None:
            return "calibration input is invalid"
        return first.render()


def has_errors(issues: list[ValidationIssue]) -> bool:
    return any(issue.severity == "error" for issue in issues)


def render_issues(issues: list[ValidationIssue]) -> str:
    return "\n".join(issue.render() for issue in issues)
