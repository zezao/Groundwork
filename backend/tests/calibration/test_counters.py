"""Durable, sanitized counters retrieval (spec §10.1, §10.10).

The counters are counts only. They survive a new engine/session (restart), and
the read surface drops any key that is not a safe internal identifier rather
than echoing it.
"""

from __future__ import annotations

import asyncio
import json

import pytest

from groundwork.calibration.cli import main
from groundwork.calibration.counters import (
    COUNTERS_FORMAT,
    CounterReadError,
    read_counters,
)
from groundwork.config import AppSettings
from groundwork.db import create_engine, create_sessionmaker
from groundwork.models import (
    increment_counter,
    normalization_counter_key,
)

CANARY = "SK-CANARY-counter-content-do-not-expose"


async def _write_counters(settings: AppSettings, keys: list[str]) -> None:
    engine = create_engine(settings)
    try:
        factory = create_sessionmaker(engine)
        async with factory() as db:
            for key in keys:
                await increment_counter(db, key)
            await db.commit()
    finally:
        await engine.dispose()


async def test_counters_are_split_and_sanitized(
    migrated_settings: AppSettings,
) -> None:
    await _write_counters(
        migrated_settings,
        [
            "tier2.verdict_vocabulary",
            "tier2.verdict_vocabulary",
            "tier1.unknown_supporting_fact",
            normalization_counter_key("answer_clarification"),
            normalization_counter_key("generate_deep_dive_probe"),
            normalization_counter_key("unknown_operation"),
            CANARY,
            "tier2.not-a-safe-key",
        ],
    )

    snapshot = await read_counters(migrated_settings)

    assert snapshot.rejections == {
        "tier1.unknown_supporting_fact": 1,
        "tier2.verdict_vocabulary": 2,
    }
    assert snapshot.normalization == {
        "answer_clarification": 1,
        "generate_deep_dive_probe": 1,
        "unknown_operation": 1,
    }
    assert snapshot.ignored == 2

    rendered = json.dumps(snapshot.as_json())
    assert CANARY not in rendered
    assert "not-a-safe-key" not in rendered


async def test_counters_survive_a_new_engine(
    migrated_settings: AppSettings,
) -> None:
    await _write_counters(
        migrated_settings,
        [
            "tier2.question_count",
            normalization_counter_key("continue_deep_dive"),
        ],
    )

    # Each read builds and disposes its own engine, so this is a restart.
    first = await read_counters(migrated_settings)
    second = await read_counters(migrated_settings)

    for snapshot in (first, second):
        assert snapshot.rejections["tier2.question_count"] == 1
        assert snapshot.normalization["continue_deep_dive"] == 1


async def test_read_counters_reports_an_unmigrated_database(
    app_settings: AppSettings,
) -> None:
    with pytest.raises(CounterReadError):
        await read_counters(app_settings)


def test_counters_cli_prints_sanitized_json(
    migrated_settings: AppSettings,
    capsys: pytest.CaptureFixture[str],
) -> None:
    asyncio.run(
        _write_counters(
            migrated_settings,
            [
                "tier2.unsourced_quantity",
                normalization_counter_key("answer_clarification"),
                CANARY,
            ],
        )
    )

    assert main(["counters"]) == 0
    output = capsys.readouterr().out
    body = json.loads(output)

    assert body["format"] == COUNTERS_FORMAT
    assert body["rejections"] == {"tier2.unsourced_quantity": 1}
    assert body["normalization"] == {"answer_clarification": 1}
    assert body["ignored_entries"] == 1
    assert CANARY not in output
