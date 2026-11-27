# Proposal

## Why

The operator needs to pick the sandbox for each DSH task, and the DSH agent must not be able to switch sandboxes or execute anything outside the chosen one (handoff §5, Phase 4). DSH also needs a working model before agent dispatch can be tested end to end, so this change folds in the orchestrator's model routing (handoff §6 for LM Studio and DeepSeek; Phase 5 for those two providers).

Change 3 of 5. It depends on `add-sandbox-manager`.

## What Changes

- Add a pinned DSH container running the `web` profile. It:
  - joins only `net-control` (to reach the manager) and `net-egress` (for model providers);
  - is published on the host's LAN and VPN interfaces via a per-host bind address (`127.0.0.1` on the macOS test host), with source ranges limited by the host firewall in change 5. TLS termination through a Traefik reverse proxy is planned separately and is not part of this change;
  - keeps its home (profile, sessions, credentials) on a persistent `dsh-home` volume;
  - gets the same hardening baseline as the other services, with no container-runtime socket.
- Add a DSH plugin, `dsh-sandbox-dispatch`, that registers model-facing tools whose target sandbox is fixed by plugin configuration and never by a tool argument:
  - run a command;
  - read a workspace file;
  - request a transfer;
  - check sandbox status.
- Add agent presets:
  - `sb1`–`sb4`, each mounting the plugin bound to one sandbox;
  - a default `select-sandbox` preset with no execution tools, so a new session cannot execute anything until the operator picks a sandbox.
- Override the shipped presets (`standard`, `ptc`, `minimal`, `cordis`) so that no preset can run shell, file or plugin-management tools inside the DSH container.
- Propagate the DSH session identity to the manager on every request, so the audit log records which session dispatched which task to which sandbox.
- Configure model routing for the orchestrator:
  - LM Studio through an OpenAI-compatible route on the host gateway;
  - DeepSeek API through DSH's credential store.
- Neither provider's credential is exposed to any sandbox.
- Add tests:
  - plugin unit tests against a stub manager;
  - automated checks of the DSH container and its composed configuration;
  - an operator-run end-to-end check per sandbox, verified automatically from the manager audit log on macOS Podman.

## Capabilities

### New Capabilities

- `dsh-sandbox-selection`: Operator-driven sandbox selection in DSH. Covers preset-to-sandbox binding, the no-execution default, the absence of local execution in DSH, task dispatch, status and result presentation, and recording of the selection.
- `model-routing`: How the DSH orchestrator reaches LM Studio and the DeepSeek API, and where their credentials are allowed to exist.

### Modified Capabilities

None. The manager contract from `add-sandbox-manager` is consumed unchanged.

## Impact

- New: `images/dsh/Containerfile`, `dsh-plugin/` (ESM package plus `node:test` unit tests), `dsh-profile/` (profile patch with presets and model routes), a `dsh` service in `compose.yaml`, and `tests/dsh/`.
- New external dependencies: pinned `node` base image and pinned `@deepseek-ai/dsh` npm release (Developer Preview: version-specific behaviour must be re-verified on upgrade).
- Requires on the macOS test host: LM Studio running with a small model loaded, and/or a DeepSeek API key entered by the operator in the DSH credential settings.
