# LLM gateway

Canonical rules: `docs/spec/spec.md` §10.1, §10.9, §11, §13, §15. This document
is the module reference for `backend/src/groundwork/llm_gateway/`.

Status: gateway, registry, per-provider key store, settings, the manual
smoke call, the Phase 1 grounded clarification path, the Phase 3 Deep Dive
operations, and the Phase 4 real `evaluate_revision` judge path implemented.
ADR 0005 is board-approved and pins `litellm==1.108.9` exactly in the
hash-verified `uv.lock`. ADR 0002's key-store implementation is awaiting the
secrets review gate (spec §17.5).

## Boundary

All provider calls go through `LLMGateway`. Domain modules call one named
operation and receive a validated Pydantic object plus `OperationMetadata`
(provider, model, capability tier, whether a repair or normalization was used,
transport attempts, duration). They never see LiteLLM types or raw payloads.

When a provider returns state that belongs to an assistant response, for example
DeepSeek thinking-mode `reasoning_content`, the transport captures it in an
opaque `RepairContinuation` handle on `OperationResult`. Domain modules treat the
handle as opaque and pass it back only through a named operation's
`repair_continuation` argument; the gateway and transport own the
provider-specific field mapping. It is a frozen sequence of provider payload
fields that product code creates only in the transport; a boundary test keeps
both the provider field names and the construction inside that module. The
continuation is transient: it is excluded
from `repr`, never persisted, and never logged. Empty or whitespace-only provider
values are discarded rather than replayed.

What this does and does not do, confirmed against the live provider on
2026-12-26 with `deepseek/deepseek-flash` (thinking mode, effort `high`):

- DeepSeek's Thinking Mode guide says that a request without `tools` does not
  need `reasoning_content` passed back, and that a value passed anyway is
  ignored. None of this application's operations send `tools`, so the replay is
  not claimed to change repair quality.
- Without the handle, LiteLLM's DeepSeek transformation inserts a single-space
  placeholder on the replayed assistant message and logs a warning that the
  model receives a blank reasoning chain. With the handle, LiteLLM forwards the
  captured value instead.
- The provider accepted the repair request with the captured value on the wire
  (no 400). A provider that rejected the field on input would turn a repair into
  an `UNSUPPORTED_CAPABILITY` error, which is why a new provider or model is
  checked the same way before its repairs are relied on.

| Operation | Result model |
|---|---|
| `answer_clarification` | `contracts.ClarificationAnswerResult` |
| `generate_deep_dive_probe` | `contracts.ProbeGenerationResult` |
| `continue_deep_dive` | `contracts.FollowUpResult` |
| `evaluate_revision` | `contracts.JudgeOutput` |

The gateway does not own product prompts or rules: the caller supplies the
messages, and the gateway adds only structural output-format instructions. The
clarification result moved into `groundwork.contracts` with the Phase 1 slice
(GRO-14); the `interview` module owns its grounding validation.

The Deep Dive slice (GRO-16) validates `ProbeGenerationResult` and
`FollowUpResult` in the `deep_dives` service after the gateway parses them. Its
additive contract change is recorded in `docs/api-contracts.md`: a probe result
may carry `category`, `rationale`, and `followup_focus`, and a follow-up result
may omit `question_text` when `close_probe` is true. The gateway exposes an
`allow_repair` flag for the two Deep Dive operations; the service sets it to
false on its own repair call, so the gateway's malformed-output repair and the
service's tier-validation repair never stack. A request has at most one
constrained repair attempt (spec §10.9).

`evaluate_revision` (GRO-39) follows the same pattern. The gateway validates the
`JudgeOutput` schema and repairs malformed output once; the evaluation service
then runs the tier-1 criterion-set and evidence-anchoring checks and, on a
failure, makes one constrained domain repair with `allow_repair=False`. Evidence
that still fails anchoring is removed and counted, never silently dropped. The
`evaluation` module owns the judge prompt (`evaluation/prompt.py`) and the
runtime (`evaluation/judge.py`); the gateway never sees rubric or anchoring
rules.

## Model transport

`ModelTransport` is the replaceable boundary. `LiteLLMTransport` is the only
module allowed to import LiteLLM or a provider SDK; an AST import-boundary test
enforces this for `litellm`, `openai`, `anthropic`, and other provider SDKs.

Each call:

- passes the credential as the per-call `api_key` argument (never environment
  variables, process globals, prompts, or LiteLLM module state);
- passes the configured `base_url` only when the registry allows it and it is
  `http`/`https` with a host;
- forces telemetry, verbose/debug info, message logging, and all
  success/failure/async/audit callbacks off;
- maps any provider exception to a `TransportError` category and drops the
  original exception text (it may echo the key or prompt).

## Provider registry

`providers.json` is checked-in data; adding a provider is an entry plus
documentation, not code. V1 ships:

- **DeepSeek** (`deepseek/` prefix, enabled): `deepseek-flash` (suggested
  default), `deepseek-chat` (legacy, kept selectable until removed), and
  `deepseek-reasoner`, tier **B**. DeepSeek's documented structured-output
  support is JSON-object mode with a blank-output caveat, so it runs at tier B.
  Model identifiers are confirmed against provider documentation and this file
  when the pin is installed.
- **Custom** (empty prefix, `is_custom`): the user supplies a LiteLLM model
  string and optionally a base URL. Defaults to tier **C** and is always
  `unverified` for calibration.

`ProviderEntry` validates provider IDs with the same rule as the secrets module
(`^[a-z0-9][a-z0-9_-]{0,39}$`), unique IDs/models, and the custom/prefix rules.

Each `ProviderModel` may also record two pieces of capability data that are not
about structured output: `reasoning_effort` (the effort the product should
request from a reasoning-capable model, or null for one that needs none) and
`max_output_tokens` (a completion budget with headroom for a model that spends
tokens on a thinking chain). `ProviderEntry.reasoning_effort(model_id)` and
`ProviderEntry.max_output_tokens(model_id)` read them; an unlisted model,
including every Custom model, returns `None` so the operation keeps its own
default and sends no effort. The registry is data, so the gateway remains
provider-agnostic: it only forwards whatever `ModelTarget.reasoning_effort`
carries, and the data is what marks a model as reasoning-capable.

## Capability tiers

| Tier | Transport mechanism | Prompt |
|---|---|---|
| A | `response_format.type = json_schema` (named, strict) | no schema injection |
| B | `response_format.type = json_object` | schema + illustrative example injected into the system message |
| C | no response format | schema + illustrative example injected into the system message |

In every tier the gateway parses and validates with Pydantic itself; it never
trusts the provider or LiteLLM to guarantee the shape.

## Model-aware generation settings

The Phase 4 judge is the operation that uses the per-model capability data.
`evaluation/judge.py` derives its completion budget and reasoning effort from
the selected model's registry entry through one helper,
`judge_generation_settings`, so the product path and the calibration runner
share one source of truth:

- `deepseek-chat` keeps the 4,096-token judge budget (`MAX_JUDGE_TOKENS`) and
  sends no reasoning effort.
- `deepseek-flash` sends `reasoning_effort=high` with a 65,536-token budget.
- `deepseek-reasoner` gets the 65,536-token budget and relies on its default
  thinking mode, so the product sends no extra effort.
- An unlisted or Custom model keeps the operation default and sends no effort.

The 65,536-token budget matches DeepSeek's default thinking-mode allowance so a
high-reasoning response is not truncated by the completion cap. The judge also
passes a 300 s per-attempt timeout (`JUDGE_TIMEOUT_SECONDS`) for the same
operation; the gateway's 60 s default remains in place for interactive calls.

The judge resolves the target, asks the gateway's registry for the selected
model's capability data, applies it to the target (effort) and the call
(budget), and never hardcodes a provider in the gateway. Calibration can
override either value explicitly for a comparison run; see
`docs/judge-calibration.md`.

The interviewer operations (`answer_clarification`,
`generate_deep_dive_probe`, `continue_deep_dive`) keep their existing call
shape: temperature 0, no `reasoning_effort`, and their per-operation completion
budgets. The active model's provider default applies. This is deliberate for
interactive latency and is documented with the conformance measurements in
`docs/interviewer-orchestration.md`; the judge is the only operation that sends
the registry effort.

## Output handling

1. **Deterministic pre-parse normalization** (`normalization.py`), applied
   identically in every tier: strip a leading BOM, strip surrounding whitespace,
   unwrap one Markdown code fence (``` or ~~~, with an optional `json` tag), and
   extract exactly one top-level JSON object when prose surrounds it. Blank
   content, no object, and more than one top-level object are left unchanged and
   therefore fail parsing. Normalization is formatting cleanup, is not a repair,
   and increments a per-operation count (count only, never content).
2. **Parse + validate** against the operation's result model. Unknown fields are
   rejected (contract models are `extra="forbid"`).
3. **One constrained repair** on a malformed result: resend the conversation
   with the full bad output (never truncated mid-JSON; and its opaque provider
   continuation, when present) and a repair instruction containing the JSON
   Schema, an example shape, and a sanitized failure summary (field locations
   and error types only — never values or prompt text). A second failure raises
   `GatewayError(MALFORMED_OUTPUT)`. Normalization may run again on the repair
   output but does not consume the repair attempt. The judge's tier-1 repair
   calls keep the complete previous JSON in the repair history and use the same
   continuation handle so provider thinking state is replayed without leaking
   provider-specific fields into domain modules. Deep Dive tier-1 repair calls
   are outside this change and still truncate both copies of the previous JSON
   to 8,000 characters.

## Reliability

- Default per-call timeout: 60 s (configurable at construction, and overridable
  per named operation with `timeout_seconds`). The judge uses a 300 s timeout
  for its high-reasoning batch call.
- Bounded provider retries: at most 3 attempts, default 2. Only retryable
  categories are retried (`rate_limit`, `timeout`, `provider_unavailable`);
  authentication, unsupported capability, and malformed output are not. A
  provider `retry_after` is honored up to 10 s. LiteLLM's own SDK-level retries
  are disabled (`max_retries=0`), so the gateway's attempt bound is the only
  retry policy.
- Provider failures are recoverable and never discard a saved candidate answer;
  callers decide how to surface them.

## Errors, logging, telemetry

Errors collapse to `authentication`, `rate_limit`, `timeout`,
`malformed_output`, `provider_unavailable`, and `unsupported_capability`, each
with a fixed public message. Logging records only operation, duration, and
outcome category — never keys, prompts, candidate content, or raw provider
payloads. `redact()` is available for any caller that must show a bounded
diagnostic. Egress and telemetry-off behavior is covered by
`backend/tests/gateway/test_egress_and_telemetry.py` using an injected fake
LiteLLM module.

## Selection, credentials, and the smoke call

`SettingsService` (`groundwork.settings`) owns the active provider/model, the
optional evaluation-model override, per-provider base URLs, and configured
status. `resolve_target` combines a stored selection with a key read from
`groundwork.secrets` at call time and returns a `ModelTarget` whose `repr` and
serialization exclude the key. Configured status is derived from the credential
file, never from SQLite.

`python -m groundwork.cli.smoke_llm` (or `make smoke-llm`) is the only live
path: it resolves the active target, calls `answer_clarification` through the
real `LiteLLMTransport`, and prints the provider, model, tier, endpoint, and a
redacted answer. It never prints the key. Automated tests inject a canned
transport and assert the key is passed per call, never reaches a prompt, and
never appears in output. A live run requires a key stored through
`python -m groundwork.cli.keys set deepseek`.

## Tests

`backend/tests/gateway/` covers all three tiers with canned provider-shaped
responses (valid, blank, malformed, fenced, prose-wrapped, two-object,
no-object), the single repair, normalization not consuming a repair, registry
and tier resolution, import boundary, egress/telemetry-off, timeouts and bounded
retries, and error/secret sanitization. No test contacts a real provider.

## Pinning

LiteLLM is exact-pinned as `litellm==1.108.9` (2026-11-14) in `pyproject.toml`
and the hash-verified `uv.lock`, and installed with `uv sync --frozen`. ADR 0005
is board-approved and records the advisory review, excluded malicious releases
(1.82.7, 1.82.8, 1.107.0), and artifact hashes. Any upgrade needs a fresh
advisory review and board approval (spec §17.5).
