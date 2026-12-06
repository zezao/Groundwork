"""Deterministic pre-parse normalization (spec §10.1).

This is formatting cleanup, not repair. It strips a leading byte-order mark,
surrounding whitespace, and one surrounding Markdown code fence, and, when the
payload contains exactly one top-level JSON object with prose around it,
extracts that object. It never guesses at broken JSON, never fixes a field, and
never consumes the single repair attempt. Blank content, no object, or more than
one top-level object is left alone and therefore fails parsing as malformed.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

_FENCE = re.compile(
    r"^(?P<fence>`{3,}|~{3,})[ \t]*(?P<info>[^\n`]*)\r?\n"
    r"(?P<body>.*?)\r?\n?[ \t]*(?P=fence)[ \t]*$",
    re.DOTALL,
)


@dataclass(frozen=True)
class NormalizationResult:
    """The cleaned payload plus an audit-friendly explanation."""

    text: str
    #: True when the returned text differs from the raw provider output.
    applied: bool
    #: Short machine-readable reasons, in the order the steps applied.
    reasons: tuple[str, ...] = ()

    @property
    def looks_like_object(self) -> bool:
        """True when ``text`` is exactly one JSON object today."""

        return _loads_object(self.text)


def normalize_payload(raw: str) -> NormalizationResult:
    """Apply the deterministic cleanup defined by spec §10.1."""

    if not isinstance(raw, str):
        return NormalizationResult(text="", applied=False, reasons=("not_text",))

    original = raw
    reasons: list[str] = []

    text = raw
    if text.lstrip("\ufeff") != text:
        reasons.append("bom")
        text = text.lstrip("\ufeff")
    stripped = text.strip()
    if stripped != text:
        reasons.append("whitespace")
        text = stripped

    fenced = _unwrap_fence(text)
    if fenced is not None:
        reasons.append("fence")
        text = fenced.strip()

    if text and not _loads_object(text):
        objects = _top_level_objects(text)
        if len(objects) == 1:
            reasons.append("prose_extracted")
            text = objects[0]
        elif len(objects) > 1:
            reasons.append("multiple_objects")
        elif not reasons:
            reasons.append("no_object")

    return NormalizationResult(
        text=text,
        applied=text != original,
        reasons=tuple(reasons),
    )


def sanitized_parse_summary(exc: BaseException) -> str:
    """Return a short validation summary that cannot echo payload content.

    Pydantic includes the offending ``input`` in ``errors()``; that input can be
    model or prompt text, so only field locations and error types are retained.
    """

    from pydantic import ValidationError

    if isinstance(exc, ValidationError):
        parts: list[str] = []
        for error in exc.errors():
            location = ".".join(str(part) for part in error.get("loc", ())) or "<root>"
            error_type = str(error.get("type", "validation_error"))
            parts.append(f"{location}: {error_type}")
        summary = "; ".join(parts)
    elif isinstance(exc, json.JSONDecodeError):
        summary = f"invalid JSON at offset {exc.pos}"
    else:
        summary = "invalid structured output"
    return summary[:500]


def _unwrap_fence(text: str) -> str | None:
    match = _FENCE.match(text)
    if match is None:
        return None
    return match.group("body")


def _loads_object(text: str) -> bool:
    if not text:
        return False
    try:
        parsed = json.loads(text)
    except ValueError:
        return False
    return isinstance(parsed, dict)


def _top_level_objects(text: str) -> list[str]:
    """Extract balanced ``{...}`` spans that are not nested inside another value."""

    objects: list[str] = []
    brace_depth = 0
    bracket_depth = 0
    start: int | None = None
    in_string = False
    escaped = False

    for index, char in enumerate(text):
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
            continue
        if char == "{":
            if brace_depth == 0 and bracket_depth == 0:
                start = index
            brace_depth += 1
        elif char == "}":
            if brace_depth > 0:
                brace_depth -= 1
                if brace_depth == 0 and bracket_depth == 0 and start is not None:
                    candidate = text[start : index + 1]
                    if _loads_object(candidate):
                        objects.append(candidate)
                    start = None
        elif char == "[":
            bracket_depth += 1
        elif char == "]" and bracket_depth > 0:
            bracket_depth -= 1

    return objects
