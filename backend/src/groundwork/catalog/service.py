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


class UnknownPinnedProblemError(KeyError):
    """A session's pinned problem/profile/rubric versions are not bundled."""

    def __init__(
        self,
        *,
        problem_id: str,
        problem_version: str,
        knowledge_profile_version: str,
        rubric_version: str,
    ) -> None:
        self.problem_id = problem_id
        self.problem_version = problem_version
        self.knowledge_profile_version = knowledge_profile_version
        self.rubric_version = rubric_version
        super().__init__(
            f"{problem_id}@{problem_version}/"
            f"{knowledge_profile_version}/{rubric_version}"
        )


_ProfileKey = tuple[str, str, str, str, str, str]


def _profile_key(profile: ProblemProfile) -> _ProfileKey:
    return (
        profile.problem_id,
        profile.problem_version,
        profile.knowledge_profile_id,
        profile.knowledge_profile_version,
        profile.rubric_id,
        profile.rubric_version,
    )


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


@lru_cache(maxsize=1)
def get_catalog_versions() -> dict[_ProfileKey, ProblemProfile]:
    """Return current and archived profiles keyed by their pinned versions."""

    profiles = {
        _profile_key(profile): profile for profile in get_catalog().values()
    }
    archive_dir = DATA_DIR / "versions"
    if not archive_dir.is_dir():
        return profiles
    problems: list[str] = []
    for path in sorted(archive_dir.glob("*/*.json")):
        try:
            profile = parse_problem_profile(
                json.loads(path.read_text(encoding="utf-8"))
            )
        except CatalogValidationError as error:
            problems.extend(
                f"{path.name}: {problem}" for problem in error.problems
            )
            continue
        key = _profile_key(profile)
        if key in profiles:
            problems.append(
                f"{path.name}: duplicate pinned profile version for "
                f"{profile.problem_id!r}"
            )
            continue
        profiles[key] = profile
    if problems:
        raise CatalogValidationError(problems)
    return profiles


def clear_catalog_cache() -> None:
    get_catalog.cache_clear()
    get_catalog_versions.cache_clear()


def get_problem_for_pins(
    *,
    problem_id: str,
    problem_version: str,
    knowledge_profile_id: str,
    knowledge_profile_version: str,
    rubric_id: str,
    rubric_version: str,
) -> ProblemProfile:
    """Resolve the exact bundled profile a session pinned (spec §14.2)."""

    key: _ProfileKey = (
        problem_id,
        problem_version,
        knowledge_profile_id,
        knowledge_profile_version,
        rubric_id,
        rubric_version,
    )
    try:
        return get_catalog_versions()[key]
    except KeyError:
        raise UnknownPinnedProblemError(
            problem_id=problem_id,
            problem_version=problem_version,
            knowledge_profile_version=knowledge_profile_version,
            rubric_version=rubric_version,
        ) from None


def list_problems() -> list[ProblemProfile]:
    return sorted(get_catalog().values(), key=lambda profile: profile.problem_id)


def get_problem(problem_id: str) -> ProblemProfile:
    try:
        return get_catalog()[problem_id]
    except KeyError as error:
        raise UnknownProblemError(problem_id) from error
