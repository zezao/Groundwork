"""Shared Pydantic configuration for frozen contract models.

Every contract model rejects unknown fields (spec §8.5 rule 2: nothing can reach
a prompt without being in the schema) and is immutable once constructed. Immut-
ability keeps a projection or snapshot from being edited after it has been
fingerprinted.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

#: Bounds shared by the artifact/graph contracts. They are generous enough for
#: the walkthrough material and any realistic attempt, and small enough that a
#: malformed payload is rejected rather than silently sent to a model.
MAX_TEXT_LENGTH = 20_000
MAX_SHORT_TEXT_LENGTH = 2_000
MAX_ANNOTATION_LENGTH = 2_000
MAX_LIST_ITEMS = 500
MAX_NODES = 500
MAX_EDGES = 2_000
MAX_ANNOTATIONS = 50

Text = Annotated[str, Field(min_length=1, max_length=MAX_TEXT_LENGTH)]
ShortText = Annotated[str, Field(min_length=1, max_length=MAX_SHORT_TEXT_LENGTH)]
Annotation = Annotated[str, Field(min_length=1, max_length=MAX_ANNOTATION_LENGTH)]
Identifier = Annotated[str, Field(min_length=1, max_length=MAX_SHORT_TEXT_LENGTH)]
Sha256Hex = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class ContractModel(BaseModel):
    """Base class for frozen, strictly typed contracts."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        validate_default=True,
        use_enum_values=False,
    )
