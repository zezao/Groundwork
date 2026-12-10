# Security and privacy

Status: key store implemented (Milestone 0). Canonical rules:
`docs/spec/spec.md` §11 and §13.

- The app binds to loopback; the container publishes `127.0.0.1:8000` only.
- No telemetry or analytics, including LiteLLM and provider-SDK callbacks.
- Provider keys live only in per-provider secret files on a host-mounted
  volume, never in SQLite, browser storage, logs, errors, exports, prompts,
  fixtures, or the repository (spec §11).
- Candidate content is untrusted data and never instructions.
- Health exposes liveness only.
- V1 is a single-user local deployment, not an authenticated multi-user
  service.

## Provider credential store

The `secrets` module implements spec §11 and ADR 0002.

- Layout: `<secrets_dir>/providers/<provider_id>.json`, each file holding
  `{"schema_version": 1, "api_key": "..."}`. V1 providers have a single
  credential field.
- `provider_id` must match `^[a-z0-9][a-z0-9_-]{0,39}$`, the same rule as the
  provider registry. Path separators, `..`, uppercase, leading punctuation, and
  over-long values are rejected before any path is built, so a provider ID can
  never become a path traversal.
- Writes go to a temporary file in the providers directory, are flushed and
  fsynced, permission-restricted, then moved over the target with
  `os.replace`. A failed write leaves the previous key intact; the temporary
  file is removed.
- On POSIX hosts the secrets directory and providers directory are `0700` and
  credential files are `0600`. On Windows and Docker Desktop, host filesystem
  ACLs govern access; POSIX mode bits do not give equivalent protection.
- Deleting one provider's file never touches another provider's key.
- A valid credential file is the only definition of "configured"; the database
  never stores a key or a configured flag. A malformed file, unsupported schema
  version, or blank key is treated as not configured and fails with a safe
  error.
- The backend reads a key only when `SettingsService.resolve_target` is about
  to build a request for that provider. The key is passed to the gateway per
  call inside a `ModelTarget` whose `repr` and serialization exclude it. It is
  never placed in an environment variable, a process-wide global, a prompt, or
  LiteLLM module state.

### CLI

The key-store and settings CLIs are the control surface until the Settings
screen (Milestone 4):

```sh
make keys ARGS="set deepseek"          # hidden prompt; or --stdin
make keys ARGS="status"
make keys ARGS="delete deepseek"

make settings ARGS="show"
make settings ARGS="set-active deepseek deepseek-flash"
make settings ARGS="set-evaluation-override --model deepseek-reasoner"
make settings ARGS="set-base-url deepseek https://api.deepseek.com"
make settings ARGS="set-base-url deepseek --clear"

make smoke-llm                          # one live gateway call
```

A key is read from a hidden prompt or standard input, never from an
argument, and the CLIs never print it. `smoke-llm` prints the provider, model,
capability tier, endpoint, and a bounded answer, never the key.

### Limits and canary test

A secret file is plaintext at rest unless the host filesystem or disk is
encrypted. Restrictive permissions reduce accidental access; they do not
protect against a user or process that already has equivalent host or container
privileges. Groundwork does not claim that file permissions are encryption.
Full-disk encryption is recommended, and the secrets directory must stay out
of source control, shared exports, and database-level backups.

`backend/tests/test_canary_key.py` stores a unique key, selects it, resolves a
target, and makes an injected gateway call. It asserts the key is absent from
every SQLite table and raw database/WAL bytes, logs, exception text and
tracebacks, an API response, the prompt messages, generated files under the
data directory, and the process environment. The credential file is the only
place allowed to contain it. Exports, immutable revisions, and evaluation
payloads arrive in later milestones; the same canary test is the surface to
extend when their stores land.
