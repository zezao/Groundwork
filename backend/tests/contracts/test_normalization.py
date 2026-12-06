"""Versioned excerpt normalization and elision anchoring (spec §10.10)."""

from __future__ import annotations

import pytest

from groundwork.contracts import (
    EXCERPT_NORMALIZATION_VERSION,
    MIN_ELISION_SEGMENT_LENGTH,
    match_excerpt,
    normalize_excerpt,
)


def test_normalization_maps_quotes_dashes_ellipsis_markdown_and_case():
    assert normalize_excerpt("\u201cHello\u201d\u2014World\u2026  **Bold** `code`") == (
        '"hello"-world... bold code'
    )


def test_normalization_collapses_whitespace():
    assert normalize_excerpt("  a\t b\n\nc  ") == "a b c"


def test_matching_ignores_quote_case_and_whitespace_differences():
    match = match_excerpt("p99 redirect latency < 100 ms.", "P99  redirect latency")
    assert match.ok
    assert match.display_text == "p99 redirect latency"


def test_matching_ignores_markdown_markers():
    match = match_excerpt("Use `code` and **emphasis** now", "use code and emphasis now")
    assert match.ok


def test_elided_excerpt_matches_in_order_from_the_revision():
    field = "The quick brown fox jumps over the lazy dog"
    match = match_excerpt(field, "The quick ... lazy dog")
    assert match.ok
    assert match.display_text == "The quick \u2026 lazy dog"


def test_unicode_ellipsis_is_an_elision():
    field = "alpha beta gamma delta epsilon"
    match = match_excerpt(field, "alpha beta\u2026delta epsilon")
    assert match.ok
    assert match.segment_count == 2


def test_elision_segment_below_minimum_is_rejected():
    field = "The quick brown fox jumps over the lazy dog"
    match = match_excerpt(field, "The ... lazy dog")
    assert not match.ok
    assert match.reason == "elision_segment_too_short"
    assert MIN_ELISION_SEGMENT_LENGTH == 8


def test_elision_segments_must_appear_in_order():
    field = "The quick brown fox jumps over the lazy dog"
    match = match_excerpt(field, "lazy dog ... The quick")
    assert not match.ok
    assert match.reason == "segment_not_found"


def test_short_field_needs_no_excerpt_and_uses_revision_text():
    match = match_excerpt("Redis", None)
    assert match.ok
    assert match.short_field
    assert match.display_text == "Redis"


def test_long_field_requires_an_excerpt():
    match = match_excerpt("x" * 250, None)
    assert not match.ok
    assert match.reason == "excerpt_required_for_long_field"


def test_short_field_with_a_wrong_excerpt_still_fails():
    match = match_excerpt("Redis", "Memcached")
    assert not match.ok


def test_display_text_always_comes_from_the_revision():
    match = match_excerpt("It\u2019s fine", "it's fine")
    assert match.ok
    assert match.display_text == "It\u2019s fine"
    assert match.normalization_rescued


def test_unsupported_normalization_version_is_rejected():
    with pytest.raises(ValueError):
        normalize_excerpt("text", version=EXCERPT_NORMALIZATION_VERSION + 1)


def test_empty_excerpt_is_rejected():
    match = match_excerpt("A" * 250, "   ")
    assert not match.ok
    assert match.reason == "excerpt_required_for_long_field"
