"""The checked-in verified-model registry (spec §10.11).

An evaluation is ``verified`` only when its exact
``(provider, model, judge-prompt version, rubric id, rubric version)``
combination is listed here as verified. Everything else, including every
Custom entry and every combination measured only against the agent-authored,
non-held-out URL Shortener fixtures, resolves to ``unverified``.

The registry is plain application data, loaded once per process. A verified
entry must also have been measured against a board-reviewed fixture set that
included an independent held-out fixture and a report committed or archived at
``report_path``; the model validator refuses a verified entry that cannot show
that basis, so the label cannot be inflated by editing a single boolean.
"""

from __future__ import annotations

import json
from datetime import datetime
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

REGISTRY_SCHEMA_VERSION = 1
REGISTRY_RELATIVE_PATH = Path("data") / "verified_models.json"

DEFAULT_REGISTRY_PATH = Path(__file__).resolve().parent / REGISTRY_RELATIVE_PATH


class RegistryError(Exception):
    """The checked-in registry is missing or does not match its schema."""


class FixtureBasis(StrEnum):
    """How the fixtures behind a result were authored and accepted (§10.11)."""

    BOARD_REVIEWED = "board_reviewed"
    AGENT_AUTHORED_NO_BOARD_REVIEW = "agent_authored_no_board_review"


class RegistryEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: str = Field(min_length=1)
    model: str = Field(min_length=1)
    judge_prompt_version: str = Field(min_length=1)
    rubric_id: str = Field(min_length=1)
    rubric_version: str = Field(min_length=1)
    verified: bool
    fixture_basis: FixtureBasis
    held_out_fixture_used: bool
    report_path: str | None = Field(default=None, min_length=1)
    #: Gateway capability tier recorded for the measured run (spec §10.1).
    capability_tier: str | None = Field(default=None, min_length=1, max_length=8)
    #: Reasoning/thinking effort used for the measured run, when one was set.
    reasoning_effort: str | None = Field(default=None, min_length=1, max_length=40)
    notes: str = ""
    recorded_at: datetime | None = None

    @model_validator(mode="after")
    def _verified_requires_basis(self) -> RegistryEntry:
        if not self.verified:
            return self
        if self.fixture_basis is not FixtureBasis.BOARD_REVIEWED:
            raise ValueError(
                "a verified entry requires a board-reviewed fixture set"
            )
        if not self.held_out_fixture_used:
            raise ValueError(
                "a verified entry requires an independent held-out fixture"
            )
        if not self.report_path:
            raise ValueError("a verified entry requires a report link")
        return self


class VerifiedModelRegistry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: int = REGISTRY_SCHEMA_VERSION
    notes: list[str] = Field(default_factory=list)
    entries: list[RegistryEntry] = Field(default_factory=list)

    def lookup(
        self,
        *,
        provider: str,
        model: str,
        judge_prompt_version: str,
        rubric_id: str,
        rubric_version: str,
    ) -> RegistryEntry | None:
        """Return the entry for an exact combination, if one is recorded."""

        for entry in self.entries:
            if (
                entry.provider == provider
                and entry.model == model
                and entry.judge_prompt_version == judge_prompt_version
                and entry.rubric_id == rubric_id
                and entry.rubric_version == rubric_version
            ):
                return entry
        return None

    def status(
        self,
        *,
        provider: str,
        model: str,
        judge_prompt_version: str,
        rubric_id: str,
        rubric_version: str,
    ) -> str:
        entry = self.lookup(
            provider=provider,
            model=model,
            judge_prompt_version=judge_prompt_version,
            rubric_id=rubric_id,
            rubric_version=rubric_version,
        )
        return "verified" if entry is not None and entry.verified else "unverified"


def load_registry(path: Path | None = None) -> VerifiedModelRegistry:
    """Load and validate the checked-in registry."""

    registry_path = path if path is not None else DEFAULT_REGISTRY_PATH
    try:
        raw = json.loads(registry_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RegistryError(
            f"could not read the verified-model registry at {registry_path.name}"
        ) from exc
    try:
        return VerifiedModelRegistry.model_validate(raw)
    except ValueError as exc:
        raise RegistryError(
            f"the verified-model registry at {registry_path.name} is invalid: {exc}"
        ) from exc


def resolve_calibration_status(
    *,
    provider: str,
    model: str,
    judge_prompt_version: str,
    rubric_id: str,
    rubric_version: str,
    registry: VerifiedModelRegistry | None = None,
) -> str:
    """Resolve ``verified``/``unverified`` for one evaluation combination."""

    active = registry if registry is not None else load_registry()
    return active.status(
        provider=provider,
        model=model,
        judge_prompt_version=judge_prompt_version,
        rubric_id=rubric_id,
        rubric_version=rubric_version,
    )


__all__ = [
    "DEFAULT_REGISTRY_PATH",
    "REGISTRY_SCHEMA_VERSION",
    "FixtureBasis",
    "RegistryEntry",
    "RegistryError",
    "VerifiedModelRegistry",
    "load_registry",
    "resolve_calibration_status",
]
