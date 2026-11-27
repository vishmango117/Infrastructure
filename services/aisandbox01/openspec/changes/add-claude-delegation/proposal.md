# Proposal

## Why

The handoff requires Claude Agent SDK as a separately delegated agent, isolated from the DSH runtime in SB4 (§3 Sandbox 4, §6). The integration must spell out:
- which tasks Claude receives;
- which files and tools it can use;
- where results go;
- how credentials are provided;
- how failures and timeouts are handled.

Putting a Claude CLI in a container is not, by itself, a delegation mechanism. This change builds that mechanism on the existing manager and DSH plugin.

Change 4 of 5. It depends on `add-dsh-sandbox-integration`.

## What Changes

- Add a pinned Claude Agent SDK runtime and a single delegation entry point, `/opt/claude/claude-task`, to the SB4 image. The entry point:
  - accepts one JSON task on stdin;
  - runs one fresh, non-interactive Claude session confined to SB4's workspace with a fixed tool allowlist;
  - prints one JSON result;
  - exits with a status-specific code.
- Switch SB4's manager command policy from `any` to an allowlist containing only `/opt/claude/claude-task`, so SB4 runs nothing else through the manager.
- Provide the Anthropic API key as a Compose secret mounted only into SB4. It is never present in DSH, the manager, other sandboxes, images or the repo.
- Keep SB4's egress at the Anthropic API allowlist, and turn off Claude Code non-essential traffic.
- Add a `claude_delegate` tool to the DSH `sb4` preset. It sends an explicit task text and returns Claude's final answer or a failure category. Input files arrive only through operator-approved transfers into `/workspace/inbox/`; Claude writes deliverables to `/workspace/outbox/<run-id>/`.
- Enforce timeouts in two places: through the manager's task timeout, and through a turn limit.
- Add tests on macOS Podman:
  - credential isolation;
  - command-policy enforcement;
  - failure categories without a key;
  - a live delegation run when a key is provided.

## Capabilities

### New Capabilities

- `claude-delegation`: Delegating explicit tasks from DSH to an isolated Claude Agent SDK session in SB4. Covers task input, tool and file scope, result handoff, credential confinement, timeouts and failure reporting.

### Modified Capabilities

None. SB4's allowlist uses the existing per-sandbox command policy from `add-sandbox-manager`, and the `claude_delegate` tool adds to the `sb4` preset without changing `dsh-sandbox-selection` behaviour.

## Impact

- Modified files:
  - `images/sandbox/Containerfile` (SB4 variant);
  - `manager/registry.json` (SB4 allowlist);
  - `compose.yaml` (SB4 secret);
  - `dsh-plugin/` (`claude_delegate` tool);
  - `dsh-profile/` (`sb4` preset row).
- New: `claude/` (entry point, policy), `tests/claude/`.
- New dependency: `@anthropic-ai/claude-agent-sdk`, pinned to an exact version with its `linux-arm64` and `linux-x64` platform payloads.
- The operator must create `secrets/anthropic-api-key` for live runs.
- Using a local, Anthropic-compatible endpoint instead of Anthropic is out of scope; handoff §3 requires separate validation for it.
