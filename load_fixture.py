#!/usr/bin/env python3
"""Throwaway board-review aid: display an authorable calibration fixture in the
Groundwork workbench.

NOT part of the product. Lives outside the repository, is never committed, and
makes no provider calls. It loads ONLY authorable fixtures through the public
session service; held-out fixtures are never referenced, converted, or loaded.

Usage (from the repository root):
    uv run python <this script> --list
    uv run python <this script> us_strong
    uv run python <this script> rtc_mediocre

One review session is created per problem and remembered in state.json next to
this script. After the first run for a problem, paste the printed localStorage
command into the browser console at http://127.0.0.1:5173 once; afterwards,
switch fixtures by re-running this script and reloading the page.

Clarifications and Deep Dive transcripts are not loaded (they are created by
the live interview flow); read them in the fixture markdown. The graph layout
is the converter's deterministic placeholder row — drag nodes freely.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from groundwork.calibration.convert import build_snapshot
from groundwork.calibration.fixtures import FIXTURE_FILENAME, load_fixture_document
from groundwork.calibration.manifest import MANIFEST_FILENAME, load_manifest
from groundwork.config import get_settings
from groundwork.db import create_engine, create_sessionmaker
from groundwork.sessions.schemas import (
    CreateSessionRequest,
    PhaseUpdateRequest,
    SaveArtifactsRequest,
    SaveGraphRequest,
)
from groundwork.sessions.service import (
    create_session,
    get_session,
    save_artifacts,
    save_graph,
    update_phase,
)

STATE_PATH = Path(__file__).resolve().parent / "state.json"
SET_DIRS = {
    "url-shortener": Path("calibration/fixtures/url_shortener"),
    "real-time-chat": Path("calibration/fixtures/real-time-chat"),
}


def authorable_index() -> dict[str, tuple[str, Path, object, object]]:
    """Map fixture_id -> (problem_id, set_dir, entry, manifest), authorable only."""
    index: dict[str, tuple[str, Path, object, object]] = {}
    for problem_id, set_dir in SET_DIRS.items():
        manifest = load_manifest(set_dir / MANIFEST_FILENAME)
        for entry in manifest.authorable:  # never manifest.held_out
            index[entry.fixture_id] = (problem_id, set_dir, entry, manifest)
    return index


def load_state() -> dict[str, str]:
    if STATE_PATH.is_file():
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    return {}


def save_state(state: dict[str, str]) -> None:
    STATE_PATH.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


async def load_fixture(fixture_id: str) -> int:
    index = authorable_index()
    if fixture_id not in index:
        print(f"unknown authorable fixture {fixture_id!r}; choose from: {', '.join(sorted(index))}")
        return 1
    problem_id, set_dir, entry, manifest = index[fixture_id]

    document = load_fixture_document(set_dir / fixture_id / FIXTURE_FILENAME)
    snapshot = build_snapshot(document, manifest, entry)

    settings = get_settings()
    engine = create_engine(settings)
    factory = create_sessionmaker(engine)
    state = load_state()
    try:
        async with factory() as db:
            session_id = state.get(problem_id)
            created = False
            if session_id is not None:
                try:
                    await get_session(db, session_id)
                except Exception:
                    session_id = None
            if session_id is None:
                response, _ = await create_session(
                    db, CreateSessionRequest(problem_id=problem_id)
                )
                session_id = response.id
                state[problem_id] = session_id
                save_state(state)
                created = True

            await save_artifacts(
                db, session_id, SaveArtifactsRequest(artifacts=snapshot.artifacts)
            )
            await save_graph(
                db,
                session_id,
                SaveGraphRequest(
                    document=snapshot.graph_document, layout=snapshot.graph_layout
                ),
            )
            response, _ = await update_phase(db, session_id, PhaseUpdateRequest(phase=3))

        artifacts = snapshot.artifacts
        graph = snapshot.graph_document
        print(f"loaded {fixture_id} (class {entry.fixture_class.value}) into session {session_id}")
        print(f"  problem: {problem_id}  phase: {response.current_phase}  revision: {response.revision}")
        print(
            "  content: "
            f"{len(artifacts.functional_requirements)} FR, "
            f"{len(artifacts.non_functional_requirements)} NFR, "
            f"{len(artifacts.assumptions)} assumptions, "
            f"{len(artifacts.estimates)} estimates, "
            f"{len(artifacts.entities)} entities, "
            f"{len(artifacts.api_operations)} API ops, "
            f"{len(graph.nodes)} nodes, {len(graph.edges)} edges"
        )
        if created:
            print("  ONE-TIME browser setup: open http://127.0.0.1:5173, then in the console:")
            print(f'    localStorage.setItem("groundwork-session-id", "{session_id}"); location.reload()')
        else:
            print("  reload http://127.0.0.1:5173 to see this fixture")
        print("  note: clarifications and Deep Dive transcripts stay in the fixture markdown")
        return 0
    finally:
        await engine.dispose()


def main() -> int:
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if args[0] == "--list":
        index = authorable_index()
        for fixture_id, (problem_id, _set, entry, _manifest) in sorted(index.items()):
            print(f"{fixture_id:<20} {entry.fixture_class.value:<22} {problem_id}")
        return 0
    return asyncio.run(load_fixture(args[0]))


if __name__ == "__main__":
    sys.exit(main())
