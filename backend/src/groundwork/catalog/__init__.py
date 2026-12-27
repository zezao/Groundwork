"""Problem catalog module (spec §8, §14).

Owns versioned problem definitions, knowledge profiles, rubric versions, and
reference solutions. The catalog is checked-in application data parsed once into
frozen models; no runtime path reads an authoring document.
"""

from .interviewer import (
    InterviewerProfile,
    UnknownInterviewerProfileError,
    get_interviewer_profile,
    list_interviewer_profiles,
)
from .profile import (
    AllowedQuantity,
    CalibrationManifestEntry,
    CatalogFact,
    CatalogValidationError,
    Concern,
    Difficulty,
    ProblemProfile,
    ReferenceAlternative,
    ReferenceSection,
    ReferenceSolution,
    RubricCriterion,
    StressScenario,
    UnspecifiedArea,
    parse_problem_profile,
    validate_problem_profile,
)
from .service import (
    UnknownPinnedProblemError,
    UnknownProblemError,
    get_problem,
    get_problem_for_pins,
    list_problems,
)

__all__ = [
    "AllowedQuantity",
    "CalibrationManifestEntry",
    "CatalogFact",
    "CatalogValidationError",
    "Concern",
    "Difficulty",
    "InterviewerProfile",
    "ProblemProfile",
    "ReferenceAlternative",
    "ReferenceSection",
    "ReferenceSolution",
    "RubricCriterion",
    "StressScenario",
    "UnknownInterviewerProfileError",
    "UnknownPinnedProblemError",
    "UnknownProblemError",
    "UnspecifiedArea",
    "get_interviewer_profile",
    "get_problem",
    "get_problem_for_pins",
    "list_interviewer_profiles",
    "list_problems",
    "parse_problem_profile",
    "validate_problem_profile",
]
