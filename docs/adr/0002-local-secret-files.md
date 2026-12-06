# 0002 — Local secret files

- Status: Proposed (Milestone 0; secret implementation owned by the key-store
  and gateway issue)
- Date: 2026-12-05

## Context

Provider keys are bring-your-own-key and must never enter SQLite, browser
storage, logs, errors, exports, prompts, fixtures, or the repository
(spec §11). Groundwork is a single-user local app, so a hosted secret service
would add a network dependency the product is explicitly avoiding. Keys must
survive a container restart and must be usable per provider without loading
another provider's credential.

## Decision

Store each provider credential in its own file under the host-mounted
`secrets` volume, one file per provider, keyed by a validated provider ID. The
file carries a schema version and the key; the key-store module owns atomic
replacement, restrictive permissions where the platform supports them, and
provider-ID validation (including path-traversal rejection). Application
settings that are not secret — active provider, model, optional evaluation
override, and base URLs — live in SQLite. Configured/not-configured status is
derived from the files and never duplicated as a stored key.

The key is read at call time and passed to the transport for that call. It is
not cached into durable state, a prompt, an export, a log, or an error.

## Consequences

- Rotating or deleting one provider's key leaves the others intact.
- A failed write must not truncate a previously valid key.
- Backup and restore must treat `secrets/` and `data/` as separate artifacts.
- The canary-key test is a release gate (spec §11, §15).
- The exact file schema, permission calls, and CLI surface are finalized by the
  key-store issue; they do not change this decision.
