# Groundwork — Spec change workflow (bounded handoff)

**Purpose.** Keep spec edits from stranding in long conversations. Every change to `docs/spec/spec.md` is one small, self-contained task that reads only what it needs, commits and pushes in its own short run, and opens a PR. The chat never edits the spec mid-thread.

## Principles

1. **One spec change = one task.** Do not edit the spec inside a long-lived conversation.
2. **Bounded context.** Each task names the exact spec section(s) and the exact change. Read the whole spec once per planning cycle; for a change, read only the named sections and their immediate neighbours (spec §17.6 is the slice map).
3. **Commit and push immediately.** Finish the task in its own run: branch, edit, commit, push, open a PR. Never leave an edit uncommitted.
4. **Never merge.** The board holds merge authority; open the PR and stop.
5. **Strategy lives in `docs/plan/`**, not in chat.

## Required fields in every spec-change task (the bounded handoff)

- **Target version:** the next `v3.x`, with a history line. Check `git log origin/main --oneline` and open PRs first; never reuse a version already claimed by an open or merged PR.
- **Spec sections:** the `docs/spec/spec.md` section(s) touched, using the §17.6 map where it applies, with line anchors if helpful.
- **Exact change:** the before/after wording, or the precise rule to add or remove.
- **Why:** the gap, ambiguity, or contradiction being resolved, linked to the conversation or task that requested it.
- **Supporting docs:** every file that must change in the same PR (`docs/contracts.md`, `docs/api-contracts.md`, `docs/walkthrough/*`), or "none".
- **Contract impact:** whether any frozen contract or model changes. If yes, stop: that is a contract bump with its own review, not a doc-only change.
- **Acceptance:** version bumped with a history line; targeted tests, lint, and typecheck run if code-adjacent; no unrelated files; PR opened.
- **Stop condition:** commit, push the branch, open the PR, report the link, and end.

## Steps

1. Fetch and start from the latest `origin/main`. Never build on a stale local `main`.
2. Create a single-purpose branch: `doc/spec-<topic>`.
3. Make only the scoped edit(s) plus the version bump and the named supporting-doc updates.
4. Run the relevant checks (tests, lint, typecheck) if the change touches code-adjacent docs that tests assert on.
5. Commit, push, open a PR. Do not merge.
6. Report: PR link, branch, target version, sections changed, checks run.

## Anti-patterns (what caused the stranding)

- Editing the spec inside a long chat and leaving it uncommitted.
- Building on a local `main` that is behind `origin/main`.
- Bundling a version bump with unrelated code or contract changes.
- Two branches or PRs claiming the same version number.
- Treating a frozen-contract change as a wording tweak.
