"""Candidate-facing catalog schemas and routes (spec §8.2, §14, §16).

Only public problem metadata is exposed. Private facts, stress scenarios,
concerns, rubric content, and the reference solution stay inside the profile and
are never serialized by this API.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from .profile import Difficulty, ProblemProfile
from .service import UnknownProblemError, get_problem, list_problems

router = APIRouter(prefix="/api/catalog", tags=["catalog"])


class CatalogProblem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    difficulty: Difficulty
    public_prompt: str
    problem_version: str
    knowledge_profile_id: str
    knowledge_profile_version: str
    rubric_id: str
    rubric_version: str
    interviewer_profile_id: str
    interviewer_profile_version: str


def _public(profile: ProblemProfile) -> CatalogProblem:
    return CatalogProblem(
        id=profile.problem_id,
        title=profile.title,
        difficulty=profile.difficulty,
        public_prompt=profile.public_prompt,
        problem_version=profile.problem_version,
        knowledge_profile_id=profile.knowledge_profile_id,
        knowledge_profile_version=profile.knowledge_profile_version,
        rubric_id=profile.rubric_id,
        rubric_version=profile.rubric_version,
        interviewer_profile_id=profile.interviewer_profile_id,
        interviewer_profile_version=profile.interviewer_profile_version,
    )


def _not_found(problem_id: str) -> HTTPException:
    return HTTPException(
        status_code=404,
        detail={
            "code": "catalog.problem_not_found",
            "message": f"unknown problem {problem_id!r}",
        },
    )


@router.get("/problems", response_model=list[CatalogProblem])
async def catalog_problems() -> list[CatalogProblem]:
    return [_public(profile) for profile in list_problems()]


@router.get("/problems/{problem_id}", response_model=CatalogProblem)
async def catalog_problem(problem_id: str) -> CatalogProblem:
    try:
        profile = get_problem(problem_id)
    except UnknownProblemError as error:
        raise _not_found(problem_id) from error
    return _public(profile)
