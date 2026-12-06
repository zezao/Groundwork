"""Versioned excerpt normalization and elision matching (spec §10.10).

Both the cited field and the model's excerpt are compared after one versioned
normalization: NFKC; curly quotes, dash variants, and the ellipsis character
each mapped to one form; Markdown emphasis and backtick markers removed;
whitespace collapsed; case folded.

The display text returned by :func:`match_excerpt` always comes from the
candidate's own field, never from the model's string. A normalization
difference can prove that text exists; it can never put model-authored wording
inside a quote.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .version import (
    EXCERPT_NORMALIZATION_VERSION,
    SUPPORTED_EXCERPT_NORMALIZATION_VERSIONS,
)

MIN_ELISION_SEGMENT_LENGTH = 8
SHORT_FIELD_MAX_NORMALIZED_LENGTH = 200

_ELISION_RE = re.compile(r"(?:\.{3,}|\u2026)")

_QUOTE_MAP = {
    "\u2018": "'",
    "\u2019": "'",
    "\u201a": "'",
    "\u201b": "'",
    "\u2032": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u201e": '"',
    "\u201f": '"',
    "\u2033": '"',
}
_DASH_MAP = {
    "\u2010": "-",
    "\u2011": "-",
    "\u2012": "-",
    "\u2013": "-",
    "\u2014": "-",
    "\u2015": "-",
    "\u2212": "-",
    "\ufe58": "-",
    "\ufe63": "-",
    "\uff0d": "-",
}
_MARKDOWN_MARKERS = frozenset({"*", "_", "`", "~"})


@dataclass(frozen=True)
class NormalizedText:
    """Normalized characters plus the original index each one came from."""

    text: str
    origins: tuple[int, ...]


def normalize_excerpt(
    text: str, version: int = EXCERPT_NORMALIZATION_VERSION
) -> str:
    """Return the versioned normalized form of ``text``."""

    return normalize_excerpt_with_map(text, version).text


def normalize_excerpt_with_map(
    text: str, version: int = EXCERPT_NORMALIZATION_VERSION
) -> NormalizedText:
    if version not in SUPPORTED_EXCERPT_NORMALIZATION_VERSIONS:
        raise ValueError(f"unsupported excerpt normalization version {version}")

    mapped: list[tuple[str, int]] = []
    for index, char in enumerate(text):
        # Per-character NFKC keeps a faithful origin map. It matches whole-string
        # NFKC for the quote/dash/ellipsis cases this contract cares about.
        for normalized_char in unicodedata.normalize("NFKC", char):
            mapped.extend(_map_char(normalized_char, index))

    collapsed = _collapse_whitespace(mapped)
    return NormalizedText(
        text="".join(char for char, _ in collapsed),
        origins=tuple(origin for _, origin in collapsed),
    )


def _map_char(char: str, origin: int) -> list[tuple[str, int]]:
    if char in _QUOTE_MAP:
        return [(_QUOTE_MAP[char], origin)]
    if char in _DASH_MAP:
        return [(_DASH_MAP[char], origin)]
    if char == "\u2026":
        return [(".", origin), (".", origin), (".", origin)]
    if char in _MARKDOWN_MARKERS:
        return []
    if char.isspace():
        return [(" ", origin)]
    return [(folded, origin) for folded in char.casefold()] or [(char, origin)]


def _collapse_whitespace(mapped: list[tuple[str, int]]) -> list[tuple[str, int]]:
    collapsed: list[tuple[str, int]] = []
    pending_space_origin: int | None = None
    for char, origin in mapped:
        if char == " ":
            if pending_space_origin is None:
                pending_space_origin = origin
            continue
        if pending_space_origin is not None and collapsed:
            collapsed.append((" ", pending_space_origin))
        pending_space_origin = None
        collapsed.append((char, origin))
    return collapsed


@dataclass(frozen=True)
class ExcerptMatch:
    ok: bool
    display_text: str | None
    reason: str | None
    normalization_rescued: bool
    short_field: bool
    segment_count: int


def match_excerpt(
    field_text: str,
    excerpt: str | None,
    *,
    version: int = EXCERPT_NORMALIZATION_VERSION,
) -> ExcerptMatch:
    """Check ``excerpt`` against ``field_text`` under the versioned rules."""

    normalized_field = normalize_excerpt_with_map(field_text, version)
    short_field = len(normalized_field.text) <= SHORT_FIELD_MAX_NORMALIZED_LENGTH

    if excerpt is None or not excerpt.strip():
        if short_field:
            return ExcerptMatch(
                ok=True,
                display_text=field_text,
                reason=None,
                normalization_rescued=False,
                short_field=True,
                segment_count=0,
            )
        return ExcerptMatch(
            ok=False,
            display_text=None,
            reason="excerpt_required_for_long_field",
            normalization_rescued=False,
            short_field=False,
            segment_count=0,
        )

    raw_parts = [part for part in _ELISION_RE.split(excerpt) if part.strip()]
    normalized_segments = [
        normalize_excerpt(part, version) for part in raw_parts
    ]
    normalized_segments = [segment for segment in normalized_segments if segment]
    if not normalized_segments:
        return ExcerptMatch(
            ok=False,
            display_text=None,
            reason="empty_excerpt",
            normalization_rescued=False,
            short_field=short_field,
            segment_count=0,
        )

    if len(raw_parts) > 1:
        for segment in normalized_segments:
            if len(segment) < MIN_ELISION_SEGMENT_LENGTH:
                return ExcerptMatch(
                    ok=False,
                    display_text=None,
                    reason="elision_segment_too_short",
                    normalization_rescued=False,
                    short_field=short_field,
                    segment_count=len(normalized_segments),
                )

    display_spans: list[str] = []
    cursor = 0
    for segment in normalized_segments:
        position = normalized_field.text.find(segment, cursor)
        if position < 0:
            return ExcerptMatch(
                ok=False,
                display_text=None,
                reason="segment_not_found",
                normalization_rescued=False,
                short_field=short_field,
                segment_count=len(normalized_segments),
            )
        start_origin = normalized_field.origins[position]
        end_origin = normalized_field.origins[position + len(segment) - 1] + 1
        display_spans.append(field_text[start_origin:end_origin])
        cursor = position + len(segment)

    rescued = not _raw_segments_in_order(field_text, raw_parts)
    return ExcerptMatch(
        ok=True,
        display_text=" \u2026 ".join(display_spans),
        reason=None,
        normalization_rescued=rescued,
        short_field=short_field,
        segment_count=len(normalized_segments),
    )


def _raw_segments_in_order(field_text: str, raw_parts: list[str]) -> bool:
    cursor = 0
    for part in raw_parts:
        position = field_text.find(part.strip(), cursor)
        if position < 0:
            return False
        cursor = position + len(part.strip())
    return True
