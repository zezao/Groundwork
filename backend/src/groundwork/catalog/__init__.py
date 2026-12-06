"""Problem catalog module (spec §8, §14).

Owns versioned problem definitions, knowledge profiles, rubric versions, and
reference solutions. The catalog is checked-in application data parsed once into
frozen models; no runtime path reads an authoring document.
"""

from .profile import (
    AllowedQuantity,
    CalibrationManifestEntry,
    CatalogFact,
    CatalogValidationError,
    Concern,
    Difficulty,
    ProblemProfile,
    ReferenceAlternative,
    ReferenceSolution,
    RubricCriterion,
    StressScenario,
    UnspecifiedArea,
    parse_problem_profile,
    validate_problem_profile,
)
from .service import (
    UnknownProblemError,
    get_problem,
    list_problems,
)

__all__ = [
    "AllowedQuantity",
    "CalibrationManifestEntry",
    "CatalogFact",
    "CatalogValidationError",
    "Concern",
    "Difficulty",
    "ProblemProfile",
    "ReferenceAlternative",
    "ReferenceSolution",
    "RubricCriterion",
    "StressScenario",
    "UnknownProblemError",
    "UnspecifiedArea",
    "get_problem",
    "list_problems",
    "parse_problem_profile",
    "validate_problem_profile",
]
