"""Parse compact artifact references used in fixtures and expectations.

Authoring syntax is ``<artifact_type>:<artifact_id>`` with an optional
``:<field>`` suffix, for example ``graph_node:redirect_cache:technology``.
Multiple references are separated by commas, semicolons, or whitespace.
"""

from __future__ import annotations

import re
from pathlib import Path

from groundwork.contracts import ArtifactRef, ArtifactType

from .errors import ValidationIssue

_REFERENCE_SEPARATOR = re.compile(r"[,;]|\s+")


def parse_artifact_ref(
    value: str,
    *,
    path: Path,
    line: int,
    issues: list[ValidationIssue],
    context: str,
) -> ArtifactRef | None:
    text = value.strip()
    if not text:
        return None
    parts = text.split(":", 2)
    if len(parts) < 2:
        issues.append(
            ValidationIssue(
                code="reference.format",
                message=f'{context}: invalid artifact reference "{text}"',
                path=path,
                line=line,
                hint="use <artifact_type>:<artifact_id>[:<field>]",
            )
        )
        return None
    raw_type, artifact_id = parts[0].strip(), parts[1].strip()
    field = parts[2].strip() if len(parts) == 3 else ""
    try:
        artifact_type = ArtifactType(raw_type)
    except ValueError:
        allowed = ", ".join(item.value for item in ArtifactType)
        issues.append(
            ValidationIssue(
                code="reference.unknown_artifact_type",
                message=f'{context}: unknown artifact type "{raw_type}"',
                path=path,
                line=line,
                hint=f"allowed artifact types: {allowed}",
            )
        )
        return None
    if not artifact_id:
        issues.append(
            ValidationIssue(
                code="reference.empty_artifact_id",
                message=f"{context}: artifact reference has an empty id",
                path=path,
                line=line,
                hint="use <artifact_type>:<artifact_id>[:<field>]",
            )
        )
        return None
    try:
        return ArtifactRef(
            artifact_type=artifact_type,
            artifact_id=artifact_id,
            field=field or None,
        )
    except ValueError as exc:
        issues.append(
            ValidationIssue(
                code="reference.invalid",
                message=f"{context}: {exc}",
                path=path,
                line=line,
            )
        )
        return None


def parse_artifact_refs(
    value: str,
    *,
    path: Path,
    line: int,
    issues: list[ValidationIssue],
    context: str,
) -> list[ArtifactRef]:
    references: list[ArtifactRef] = []
    for token in _REFERENCE_SEPARATOR.split(value.strip()):
        if not token:
            continue
        reference = parse_artifact_ref(
            token, path=path, line=line, issues=issues, context=context
        )
        if reference is not None:
            references.append(reference)
    return references
