# 0005 — LiteLLM transport and pinning

- Status: **Accepted** (board-approved 2026-12-06 through Paperclip interaction
  `9a8b1a3f-703e-4db6-be21-2b66569b48dc`; dependency / supply-chain gate, spec
  §17.5)
- Date: 2026-12-06
- Owner: Backend Engineer

## Context

LiteLLM is the Python SDK only (not the proxy server), used exclusively inside
`backend/src/groundwork/llm_gateway/transport.py`, with telemetry, callbacks, and
message logging disabled (spec §10.1). Adding or upgrading LiteLLM — or any
dependency that runs with access to provider credentials — requires human
approval (spec §17.5). Groundwork stores users' provider keys, so the supply
chain is part of the key-store threat model (spec §11).

## Supply-chain review (2026-12-06)

Checked the PyPI release index and the OSV/`pypi` advisory database for
`litellm` on 2026-12-06.

- **Malicious releases, excluded.** `1.82.7`, `1.82.8` (March 2026, credential
  harvesting `MAL-2026-2144` / `PYSEC-2026-2`) and `1.107.0` (2026-10-21,
  build-injected credential stealer and interpreter-start backdoor,
  `MAL-2026-2144`) must never be installed. The `1.107.0rc1`/`rc2` prereleases
  are reported as unaffected, but the whole `1.107` line is excluded as a
  precaution.
- **Relevant fixed advisories.** Credential exfiltration/SSRF in proxy routing
  (`GHSA-3cv6-jpf6-8222`, fixed through `1.96.2`) and proxy-admin privilege
  escalation (`GHSA-7hp6-4w63-5g45`, fixed in `1.104.0rc2` and the `1.100.4`
  line). The proposed pin is past both fixes.
- **Proxy-only advisories.** Most remaining entries (MCP proxy, SSO debug, UI
  user enumeration, proxy key SQL, admin-key handlers) affect the LiteLLM proxy
  server, which Groundwork does not use. They are still recorded here because the
  SDK ships the proxy modules.
- **Soak.** The proposed version has been public for more than two weeks.

## Decision (approved 2026-12-06)

Pin **`litellm==1.108.9`** (uploaded 2026-11-14, `requires_python >=3.10,<3.15`)
exactly, in `pyproject.toml` and the hash-verified `uv.lock`, and install with
`uv sync --frozen` so uv verifies distribution hashes from the lockfile. The
Docker build must never install an unpinned "latest". The pin and its resolved
transitive set are in `uv.lock`; artifact hashes match the table below.

Recorded hashes for `1.108.9` (PyPI, 2026-12-06):

| Artifact | SHA-256 |
|---|---|
| `litellm-1.108.9.tar.gz` | `bc659a3757930bf5ece19b327711f04c88821325f0ebe8ce5961606a6ad2258d` |
| `litellm-1.108.9-cp310-abi3-manylinux_2_28_x86_64.whl` | `bd1f4513e1aec4c5b3fd98477e63737c6ae89bd281d643b6cfabba6e2858da56` |
| `litellm-1.108.9-cp310-abi3-manylinux_2_28_aarch64.whl` | `0e9992412e965d9eff5faf108bc7e0197d0b1850d44380c31c83f082d1037326` |
| `litellm-1.108.9-cp310-abi3-macosx_11_0_arm64.whl` | `2f5bc2df513fdca295fe3f7c2747d82ad9d0ee65bb0650a0ac2245e61d5bb568` |
| `litellm-1.108.9-cp310-abi3-macosx_10_12_x86_64.whl` | `c144726403d57863c324c6d1b261f4c91ce6f2ea19ad301d9bade9559056a970` |
| `litellm-1.108.9-cp310-abi3-win_amd64.whl` | `af83994ecc61d47befbcf3780b43927a349ec262bacb2237e28d11bd843beb65` |

The dependency and its transitive resolution were reviewed as one unit before
the pin was added.

## Consequences

- Only `llm_gateway/transport.py` imports LiteLLM (also enforced by an AST
  import-boundary test). The gateway and domain modules never see LiteLLM types.
- Credentials are passed to `litellm.acompletion` per call; LiteLLM global
  state, environment variables, and callbacks are never used. Telemetry,
  verbose/debug logging, message logging, and all success/failure/audit
  callbacks are forced off on every call.
- The gateway test suite runs against a canned transport and an injected fake
  `litellm` module, so CI never contacts a provider. A manual real-provider smoke
  call (owned by the key-store issue) is the only live path.
- Upgrading LiteLLM, or changing this pin, requires a fresh advisory review, a
  new ADR revision (version, date, hashes), and board approval. Automated
  dependency-update tools may open a pull request but must not merge it.
- If the approval is declined, the gateway remains usable with the
  `ModelTransport` interface and a non-LiteLLM transport, and no credential-
  bearing dependency is added.
