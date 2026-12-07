"""Read-only, sanitized retrieval of the local counters (spec §10.1, §10.10).

The durable counters live in ``validation_rule_counts``: the stable tier-1 and
tier-2 rejection rule IDs plus the ``normalization.<operation>`` keys added by
each service path. This module exposes them as counts only. It never reads or
returns a rule message, prompt, candidate text, provider payload, or credential
(spec §10.10).

The surface is deliberately conservative: only keys that match a safe internal
identifier shape are returned, so unexpected rows (for example a key that was
somehow written with secret-like content) are counted as ignored rather than
echoed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from groundwork.config import AppSettings
from groundwork.db import create_engine, create_sessionmaker
from groundwork.models import (
    ValidationRuleCount,
    is_normalization_counter,
    normalization_operation,
)

COUNTERS_FORMAT = "groundwork.counters.v1"

#: Rule IDs are lowercase dotted identifiers (``tier2.verdict_vocabulary``).
#: Anything else is not a counter this surface knows how to expose.
_SAFE_KEY = re.compile(r"^[a-z][a-z0-9_.]{0,127}$")


class CounterReadError(Exception):
    """The counters cannot be read (for example the database is not migrated)."""


@dataclass(frozen=True)
class CountersSnapshot:
    """Per-rule rejection counts and per-operation normalization counts."""

    rejections: dict[str, int] = field(default_factory=dict)
    normalization: dict[str, int] = field(default_factory=dict)
    ignored: int = 0

    def as_json(self) -> dict[str, object]:
        return {
            "format": COUNTERS_FORMAT,
            "rejections": dict(sorted(self.rejections.items())),
            "normalization": dict(sorted(self.normalization.items())),
            "ignored_entries": self.ignored,
        }


async def read_counters(settings: AppSettings) -> CountersSnapshot:
    """Read the durable counters from the configured database, sanitized."""

    engine = create_engine(settings)
    try:
        factory = create_sessionmaker(engine)
        async with factory() as db:
            try:
                result = await db.scalars(select(ValidationRuleCount))
                rows = [
                    (str(record.rule_id), int(record.count or 0))
                    for record in result.all()
                ]
            except OperationalError:
                raise CounterReadError(
                    "the counters table is not initialized; run the migrations"
                ) from None
    finally:
        await engine.dispose()

    return _sanitize(rows)


def _sanitize(rows: list[tuple[str, int]]) -> CountersSnapshot:
    rejections: dict[str, int] = {}
    normalization: dict[str, int] = {}
    ignored = 0
    for key, raw_count in rows:
        if _SAFE_KEY.fullmatch(key) is None:
            ignored += 1
            continue
        count = max(0, raw_count)
        if is_normalization_counter(key):
            operation = normalization_operation(key)
            normalization[operation] = count
        else:
            rejections[key] = count
    return CountersSnapshot(
        rejections=rejections, normalization=normalization, ignored=ignored
    )
