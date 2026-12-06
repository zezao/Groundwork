"""Deep Dive transcript authoring and conversion."""

from __future__ import annotations

from pathlib import Path

from helpers import EXAMPLE, make_authored_set

from groundwork.calibration import (
    build_snapshot,
    has_errors,
    load_fixture_document,
    load_manifest,
    validate_set,
)
from groundwork.contracts import ProbeStatus, TurnOperation, TurnRole

TRANSCRIPT = """
## Deep Dive transcript

### Probe 1 — Hot key eviction

- concern_id: hot_link_read_concentration
- topic: Hot/viral short URLs
- category: read_concentration
- stress_scenario_id: viral_link_5000_rps
- references: graph_node:redirect_cache; graph_node:link_store
- status: completed

> **INTERVIEWER:** Your redirect path reads the cache first. What happens when one key goes viral?
>
> **CANDIDATE:** The cache absorbs it as one hot entry;
> if it is evicted, Link Store serves the read.
>
> **INTERVIEWER:** Walk me through the fallback if Link Store is saturated.
"""

EXPECTATIONS = """\
# Expectations — us_strong

## Fixture

| field | value |
| --- | --- |
| fixture_id | us_strong |
| class | strong |

## Criterion: arch.deep_dive_reasoning

- acceptable_statuses: pass, partial
- evidence_should_cite:
  - deep_dive_turn:turn_probe_1_2
- must_not_claim:
  - The candidate added request coalescing.
- rationale: The answer describes the hot key and names the database fallback.
"""


def test_completed_transcript_converts_to_probes_and_turns(tmp_path: Path):
    set_dir = make_authored_set(
        tmp_path,
        fixture_text=EXAMPLE.read_text(encoding="utf-8") + TRANSCRIPT,
        expectations_text=EXPECTATIONS,
    )
    issues = validate_set(set_dir)
    assert not has_errors(issues), "\n".join(issue.render() for issue in issues)

    manifest = load_manifest(set_dir / "manifest.md")
    entry = manifest.fixture("us_strong")
    assert entry is not None
    document = load_fixture_document(set_dir / "us_strong" / "fixture.md")
    snapshot = build_snapshot(document, manifest, entry)

    assert len(snapshot.deep_dive_probes) == 1
    probe = snapshot.deep_dive_probes[0]
    assert probe.probe_id == "probe_1"
    assert probe.status is ProbeStatus.COMPLETED
    assert probe.follow_up_count == 1
    assert probe.stress_scenario_id == "viral_link_5000_rps"
    assert [reference.artifact_id for reference in probe.references] == [
        "redirect_cache",
        "link_store",
    ]
    assert probe.context_snapshot.design_context.deep_dive_turns == []

    turns = snapshot.deep_dive_turns
    assert [turn.turn_id for turn in turns] == [
        "turn_probe_1_1",
        "turn_probe_1_2",
        "turn_probe_1_3",
    ]
    assert [turn.role for turn in turns] == [
        TurnRole.INTERVIEWER,
        TurnRole.CANDIDATE,
        TurnRole.INTERVIEWER,
    ]
    assert [turn.operation for turn in turns] == [
        TurnOperation.PRIMARY_PROBE,
        TurnOperation.CANDIDATE_RESPONSE,
        TurnOperation.FOLLOW_UP,
    ]


def test_skipped_transcript_has_a_question_but_no_candidate_turn(tmp_path: Path):
    transcript = TRANSCRIPT.replace("status: completed", "status: skipped").replace(
        "> **CANDIDATE:** The cache absorbs it as one hot entry;\n"
        "> if it is evicted, Link Store serves the read.\n>\n",
        "",
    )
    set_dir = make_authored_set(
        tmp_path,
        fixture_text=EXAMPLE.read_text(encoding="utf-8") + transcript,
        expectations_text=EXPECTATIONS,
    )
    manifest = load_manifest(set_dir / "manifest.md")
    entry = manifest.fixture("us_strong")
    assert entry is not None
    document = load_fixture_document(set_dir / "us_strong" / "fixture.md")
    snapshot = build_snapshot(document, manifest, entry)

    assert snapshot.deep_dive_probes[0].status is ProbeStatus.SKIPPED
    assert all(
        turn.role is not TurnRole.CANDIDATE for turn in snapshot.deep_dive_turns
    )


def test_completed_probe_without_a_candidate_turn_is_rejected(tmp_path: Path):
    transcript = TRANSCRIPT.replace(
        "> **CANDIDATE:** The cache absorbs it as one hot entry;\n"
        "> if it is evicted, Link Store serves the read.\n>\n",
        "",
    )
    set_dir = make_authored_set(
        tmp_path,
        fixture_text=EXAMPLE.read_text(encoding="utf-8") + transcript,
        expectations_text=EXPECTATIONS,
    )
    issues = validate_set(set_dir)
    assert has_errors(issues)
    assert any(issue.code == "fixture.probe_no_answer" for issue in issues)
