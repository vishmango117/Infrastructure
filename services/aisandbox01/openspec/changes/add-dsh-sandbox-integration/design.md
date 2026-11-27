# Design

## Context

- Consumes the manager HTTP contract from `add-sandbox-manager` design D4 unchanged: client bearer token, `X-DSH-Session` header, polling task API, error codes.
- Upstream DSH facts checked against `deepseek-ai/deepseek-harness` master docs on 2026-11-12. They must be re-checked against the pinned release, because DSH is a Developer Preview.
  - DSH is composed from Cordis plugin rows. Layers apply in this order: profile bundles → profile `cordis.patch.yml` → home patch → `--patch` overlays. A patch keyed by row id replaces that row's whole config. `dsh --profile web --dump-config` prints the composed tree.
  - Each Web browser session selects an agent preset, `standard` by default. Preset definitions are `@deepseek-ai/dsh-agent-preset` rows whose `plugins` own the session's tools. The Web bundle disables the base's process-wide per-agent tool rows, so the preset roster decides tools. Presets are not security sandboxes: plugin code runs in the Host.
  - Tools are registered through `ctx.tools.register(defineTool({...}))` from `@deepseek-ai/dsh-tools`. `execute(args, exec)` must honour `exec.signal`, and expected failures throw `HarnessError` subclasses with a stable `code`.
  - Model adapters:
    - `@deepseek-ai/dsh-llm-pi-ai` supports `providers.<route>.{api, baseURL, models, apiKeyEnv}`, which covers OpenAI-compatible gateways such as LM Studio.
    - `@deepseek-ai/dsh-llm-deepseek-api-key` resolves `apiKeyEnv` (default `DEEPSEEK_API_KEY`) through `ctx.credentials`.
    - `credentials-local` stores the credentials document at `$DSH_HOME/.credentials.yaml`.
  - Web flags: `--host`, `--port`, `--no-open`, `--trusted-host`. SSH-based remote execution packages exist upstream but were rejected in favour of the manager (user decision).

## Goals / Non-Goals

**Goals:**
- The agent can execute only inside the operator-selected sandbox, and only through the manager.
- The integration is expressed as a repo-owned plugin plus a `--patch` overlay, so it is reproducible and wins over UI edits.
- The orchestrator uses LM Studio and DeepSeek, with the DeepSeek key only in DSH's credential store.

**Non-Goals:**
- Custom Web UI components: default tool cards are used.
- Streaming task output or background jobs.
- Claude delegation (change 4).
- Proxying DSH's own egress through Squid.

## Decisions

### D1. DSH container

`images/dsh/Containerfile` builds from `node:<LTS>-slim@sha256:<multi-arch index>` and runs `npm install -g @deepseek-ai/dsh@<exact version>`. The exact version is chosen at implementation time and recorded in the README. The image copies `dsh-plugin/` and `dsh-profile/`.

Service `dsh`:
- user 10002;
- `DSH_HOME=/home/dsh/.dsh` on the `dsh-home` volume;
- `umask 077` in the entrypoint;
- networks `net-control` and `net-egress`;
- `extra_hosts` host-gateway;
- ports `${DSH_BIND}:${DSH_PORT}:3080`. `DSH_BIND` is `127.0.0.1` in the macOS example and `0.0.0.0` in the Ubuntu example, so the UI is reachable from LAN and VPN clients, with source ranges enforced by the host firewall (change 5). Plain HTTP until the planned Traefik reverse proxy adds TLS;
- the client token as a Compose secret.

Hardening anchor: `cap_drop: ALL` and `no-new-privileges`. `read_only: true` is used if the pinned release runs with only `DSH_HOME` and `/tmp` writable; a task verifies this, and any exception is documented.

Command: the entrypoint resolves the container's own IPv4 (`hostname -i`, first address — the pinned
release rejects wildcard binds) and runs
`dsh web --host <container-ip> --port 3080 --no-open --trusted-host localhost:${DSH_PORT}
--trusted-host 127.0.0.1:${DSH_PORT} [--trusted-host <each entry of DSH_TRUSTED_HOSTS>] --patch /run/dsh/sandbox.patch.yml`.
`DSH_TRUSTED_HOSTS` (local env file) lists the LAN/VPN host names or addresses clients use; it is
comma-separated. The UI is authenticated by the per-process launch token printed on the `dsh web:` line
(read it with `$COMPOSE logs dsh`), which the browser exchanges for a signed cookie.

**Alternative:** run DSH on the host (handoff "existing DSH"). Rejected: a containerised DSH has no host shell, so a prompt-injected agent that somehow reached local tools would still land in a hardened container with no runtime socket. The existing host DSH install is only backed up and inventoried in change 5.

### D2. Profile overlay via `--patch`, rendered at start

`dsh-profile/sandbox.patch.yml.tmpl` holds every row this deployment owns. `dsh-profile/render.mjs` (no dependencies) resolves the container address, ensures the plugin is seeded into `$DSH_HOME/profiles/web/node_modules` (package plus `@deepseek-ai` symlinks to the pinned install — docs/dsh-verified-facts.md, "Why not `dsh plugin add`"), substitutes `${INFERENCE_HOST}`/`${LMSTUDIO_MODELS}`/`${DSH_TRUSTED_HOSTS}` into `/run/dsh/sandbox.patch.yml` (tmpfs), then execs DSH with `--patch`.

**Why `--patch`:** it is the last layer, so operator edits in the Agent presets settings page (saved to the profile `cordis.patch.yml`) cannot re-enable local execution in an overridden preset.

**Alternative:** seed the profile patch once. Rejected: UI edits would silently override security-relevant rows.

### D3. Presets

The overlay sets `agent-preset-registry` `config.default: select-sandbox` and defines:
- `select-sandbox`: no tools; a short persona telling the operator to pick an SB preset.
- `sb1`…`sb4` (row ids `preset-sb1`…`preset-sb4`): each mounts one `dsh-sandbox-dispatch` row with `config.sandboxId` set to its sandbox, plus `tool-todo` and `tool-ask-user` (no execution side effects).
- `standard`, `ptc`, `minimal`, `cordis`: overridden by their real row ids `preset-standard`, `preset-ptc`, `preset-minimal`, `preset-cordis` with an empty `plugins` list.

The web layer already disables the base's per-agent tool rows (docs/dsh-verified-facts.md #9), so the
overlay only owns the roster; the phase test asserts that no enabled row mounts local execution tools.

### D4. `dsh-sandbox-dispatch` plugin

Plain ESM JavaScript with no build step. It exports `name`, `inject = ['tools']` and `apply(ctx, config)`, and resolves `@deepseek-ai/dsh-tools` from the DSH install.

Config: `{ sandboxId: "SB1".."SB4", managerUrl, tokenFile }`. Mounting fails if `sandboxId` is not one of the four.

Tools (none takes a sandbox or URL for execution or file access):

| Tool | Args | Manager call |
|---|---|---|
| `sandbox_run` | exactly one of `command` (string → `["sh","-lc",command]`) or `argv[]`; `cwd?`, `timeout_s?` | POST task, poll every 1 s backing off to 5 s, until terminal |
| `sandbox_read_file` | `path` | GET files (text returned; binary reported as size + SHA-256) |
| `sandbox_status` | – | GET sandbox |
| `sandbox_request_transfer` | `path`, `destination` (enum of the other three IDs) | POST transfers |

Behaviour:
- `exec.signal` abort → POST cancel, then rethrow the abort.
- Manager errors → a `HarnessError` subclass (imported from `@deepseek-ai/dsh-llm`) with code `SANDBOX_<MANAGER_CODE>`, with a message naming the sandbox.
- Every request sends `X-DSH-Session: exec.agent?.sessionId ?? exec.agent?.session?.id ?? exec.agent?.id`. The runtime
  Agent exposes `session`/`id` (probed); the declared `Agent.sessionId` is absent there, so the fallback chain is required.

**Module resolution (verified):** plugin names resolve from the profile directory (`…profiles/web/`); a
package in `profiles/web/node_modules/<name>` resolves, and its `@deepseek-ai/*` imports resolve through
sibling symlinks to the pinned install. `dsh plugin add` was rejected for this deployment because it would
fetch a second DSH tree from the registry at runtime (docs/dsh-verified-facts.md, "Why not `dsh plugin add`").

### D5. Model routing

The overlay adds a `dsh-llm-pi-ai` route `lmstudio` with `api: openai-completions`, `baseURL: http://${INFERENCE_HOST}:1234/v1` and `models` from `LMSTUDIO_MODELS`.

The DeepSeek API-key adapter row is kept (or enabled) with the default `apiKeyEnv`. The operator stores the key through DSH's credential settings, which write it to `$DSH_HOME/.credentials.yaml` under `umask 077`.

No provider key ever goes into Compose, env files or images.

DSH reaches the internet directly via `net-egress`. It is the trusted orchestrator; its egress is not filtered by Squid (see Risks).

### D6. Verification layers

1. **Plugin unit tests:** `node --test` inside the DSH image against a stub manager (`node:http`). They cover schema shape, binding, the command/argv exclusivity, error mapping, cancellation → cancel call, and the session header.
2. **Automated stack tests** (`tests/dsh/`, pytest):
   - DSH has no runtime socket;
   - DSH cannot reach any runner but can reach the manager;
   - `--dump-config` assertions for D3;
   - credential-file mode;
   - a key-absence scan across sandboxes, the repo and images (skipped when no key is stored).
3. **Operator E2E** (`tests/dsh/E2E.md`): per-preset prompts for each SB, the default-preset refusal, a stopped-SB1 failure, cancelling `sleep 300` in SB3, and a transfer request. Afterwards `pytest tests/dsh/test_e2e_audit.py` asserts the matching audit records (sandbox, session id, status). This proves the result through the manager rather than through model output.

## Risks / Trade-offs

- [DSH Developer Preview breaking changes] → Exact version pin. Tasks 1.x re-verify every upstream fact above, and the README records the verified version. Upgrades rerun the change 3 gate.
- [Model may ignore tools or hallucinate output] → Acceptance relies on manager audit records, not on model text.
- [Presets are not a security boundary; plugin code runs in the DSH Host] → The security boundary remains the manager plus the containers. DSH holds only the client token, which cannot approve transfers or restart sandboxes.
- [DSH egress unfiltered] → Accepted, because DSH has no local execution tools. Revisit with `NODE_USE_ENV_PROXY` through Squid if the pinned Node supports it.
- [Web workspace/file panes show the DSH container's filesystem] → No file tools are mounted, so panes stay empty; documented.
- [LM Studio on macOS vs Ubuntu bind addresses differ] → `INFERENCE_HOST` per env file; Ubuntu firewall in change 5.

## Migration Plan

Additive to change 2. Adds the `dsh` service and `dsh-home` volume.

Rollback: remove the `dsh` service; the manager and sandboxes are unaffected. `dsh-home` is preserved for re-deploy.
