"""Liveness endpoint.

The health route reports process liveness only. It must never expose paths,
database locations, provider configuration, secret state, or model choices
(spec §13).
"""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(prefix="/api", tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse()
