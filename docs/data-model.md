# Data model

Status: skeleton. Canonical rules: `docs/spec/spec.md` §8.4 and §9.

SQLite is used with WAL journalling, enforced foreign keys, short write
transactions, and Alembic migrations. The database and the per-provider secret
directory are persisted on host-mounted container volumes.

Milestone 0 baseline contains:

- `app_settings` — non-secret key/value settings.
- `smoke_records` — a seed record proving data survives a restart.

Interview-domain records arrive with the frozen-contract package.

## LLM settings keys

The `settings` module stores only non-secret values in `app_settings`. The
current keys are:

| Key | Value |
|---|---|
| `llm.active_provider_id` | Active registry provider ID. |
| `llm.active_model` | Active model ID for that provider. |
| `llm.evaluation_provider_id` | Optional provider ID for the judge override. |
| `llm.evaluation_model` | Optional judge model override. |
| `llm.base_url.<provider_id>` | Optional user-configured base URL. |

Provider API keys are never stored here. Whether a provider is configured is
derived from the per-provider credential file under
`<secrets_dir>/providers/<provider_id>.json` (spec §11). A provider base URL is
only accepted when the registry marks that provider as allowing a custom base
URL, and it must be an absolute `http` or `https` URL with a host.
