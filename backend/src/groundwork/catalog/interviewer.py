"""Versioned interviewer profiles (spec §4, §9, §14.2).

An interviewer profile is versioned application configuration: it describes the
behavior and the hard question budgets the backend enforces. The catalog owns
these definitions so a session can pin one and a probe records the exact version
used (spec §9, §14.2).

V1 ships a single active profile, ``standard``. The abstraction exists so future
``guided`` and ``senior_staff`` profiles can be added without redesigning the
orchestration contract; those modes are not selectable in V1 and are not
registered here.
"""

from __future__ import annotations

from dataclasses import dataclass


class UnknownInterviewerProfileError(KeyError):
    """A pinned interviewer profile ID/version is not bundled."""

    def __init__(self, profile_id: str, version: str) -> None:
        self.profile_id = profile_id
        self.version = version
        super().__init__(f"{profile_id}@{version}")


@dataclass(frozen=True)
class InterviewerProfile:
    """One versioned interviewer behavior and budget configuration.

    The budgets are upper bounds the backend enforces before any provider call;
    a model request that would exceed them is closed or rejected server-side.
    """

    profile_id: str
    version: str
    difficulty: str
    description: str
    max_primary_probes: int
    max_follow_ups_per_probe: int
    allow_hints: bool
    challenge_assumptions: bool
    explore_alternatives: bool
    breadth_vs_depth: str

    def __post_init__(self) -> None:
        if not self.profile_id or not self.version:
            raise ValueError("interviewer profile id and version must be set")
        if self.max_primary_probes < 1:
            raise ValueError("max_primary_probes must be at least 1")
        if self.max_follow_ups_per_probe < 0:
            raise ValueError("max_follow_ups_per_probe must be non-negative")


#: V1's only active profile (spec §4, "Bounded V1 interviewer profile").
_STANDARD = InterviewerProfile(
    profile_id="standard",
    version="1",
    difficulty="standard",
    description=(
        "Balanced system design interviewer: rigorous, concise, respectful, and "
        "focused on the candidate's actual design and reasoning."
    ),
    max_primary_probes=3,
    max_follow_ups_per_probe=2,
    allow_hints=False,
    challenge_assumptions=True,
    explore_alternatives=True,
    breadth_vs_depth="breadth first over the most consequential unexplored concerns",
)

_PROFILES: dict[tuple[str, str], InterviewerProfile] = {
    (_STANDARD.profile_id, _STANDARD.version): _STANDARD,
}


def get_interviewer_profile(profile_id: str, version: str) -> InterviewerProfile:
    try:
        return _PROFILES[(profile_id, version)]
    except KeyError as error:
        raise UnknownInterviewerProfileError(profile_id, version) from error


def list_interviewer_profiles() -> list[InterviewerProfile]:
    return sorted(_PROFILES.values(), key=lambda profile: (profile.profile_id, profile.version))
