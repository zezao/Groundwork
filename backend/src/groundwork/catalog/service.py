"""Loading and lookup for the versioned problem catalog (spec §14)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from .profile import (
    CatalogValidationError,
    ProblemProfile,
    parse_problem_profile,
)

DATA_DIR = Path(__file__).resolve().parent / "data"


class UnknownProblemError(KeyError):
    def __init__(self, problem_id: str) -> None:
        self.problem_id = problem_id
        super().__init__(problem_id)


def _load_profiles(directory: Path) -> dict[str, ProblemProfile]:
    if not directory.is_dir():
        raise CatalogValidationError([f"catalog data directory {directory} does not exist"])

    profiles: dict[str, ProblemProfile] = {}
    problems: list[str] = []
    for path in sorted(directory.glob("*.json")):
        try:
            profile = parse_problem_profile(json.loads(path.read_text(encoding="utf-8")))
        except CatalogValidationError as error:
            problems.extend(f"{path.name}: {problem}" for problem in error.problems)
            continue
        if profile.problem_id in profiles:
            problems.append(f"{path.name}: duplicate problem id {profile.problem_id!r}")
            continue
        profiles[profile.problem_id] = profile

    if problems:
        raise CatalogValidationError(problems)
    if not profiles:
        raise CatalogValidationError([f"no problem profiles found in {directory}"])
    return profiles


@lru_cache(maxsize=1)
def get_catalog() -> dict[str, ProblemProfile]:
    """Return the bundled catalog, validated once per process."""

    return _load_profiles(DATA_DIR)


def clear_catalog_cache() -> None:
    get_catalog.cache_clear()


def list_problems() -> list[ProblemProfile]:
    return sorted(get_catalog().values(), key=lambda profile: profile.problem_id)


def get_problem(problem_id: str) -> ProblemProfile:
    try:
        return get_catalog()[problem_id]
    except KeyError as error:
        raise UnknownProblemError(problem_id) from error
