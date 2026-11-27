# Design

## Context

- Reuses existing contracts:
  - change 1: SB4 Node variant, SB4 egress allowlist `api.anthropic.com`;
  - change 2: per-sandbox `command_policy`, task timeout with process-group kill, stdin on tasks, bounded file reads, operator-approved transfers into `inbox/`;
  - change 3: the `dsh-sandbox-dispatch` plugin and `sb4` preset.
- Facts checked in `@anthropic-ai/claude-agent-sdk@0.3.322` `sdk.d.ts` on 2026-11-12:
  - `query()` options include `allowedTools`, `disallowedTools`, `permissionMode` (`'default' | 'acceptEdits' | 'bypassPermissions' | 'plan' | 'dontAsk' | 'auto'`), `maxTurns`, `settingSources`, `env`, `systemPrompt` and `abortController`;
  - platform payloads ship as optional dependencies for `linux-arm64` and `linux-x64`.
- Upstream DSH ships `dsh-subagent-claude-code`. It spawns Claude Code through DSH's own subprocess seam in the DSH workspace, reads host Claude settings and has no wall-clock timeout. That would put execution back inside the DSH container, so it is rejected (see D1).

## Goals / Non-Goals

**Goals:**
- Claude runs only in SB4, starts only through one entry point, uses a fixed tool set, and holds the only copy of the Anthropic key.
- The deliverable path is predictable and DSH can retrieve it through existing manager reads.

**Non-Goals:**
- Multi-turn conversations, resume, streaming progress, MCP servers for Claude.
- A local Anthropic-compatible endpoint.
- Cost accounting.

## Decisions

### D1. Entry point in SB4 instead of the DSH Claude Code provider

`claude/claude-task.mjs` is installed as `/opt/claude/claude-task` (executable, with a Node shebang). The SB4 image adds `@anthropic-ai/claude-agent-sdk@<exact>` under `/opt/claude/node_modules`, installed with `npm ci` from a committed lockfile at build time.

Flow:
1. Read and validate stdin JSON `{task, max_turns?}`.
2. Read the key from `/run/secrets/anthropic-api-key`. If it is missing → `credential_missing`.
3. Create a run ID and `/workspace/outbox/<run-id>/`.
4. Call `query()` with:
   - `cwd: /workspace`;
   - `allowedTools` and `disallowedTools` from `/opt/claude/policy.json`;
   - `permissionMode: 'dontAsk'`;
   - `maxTurns` (default 30, capped by policy);
   - `settingSources: []`, so workspace and user settings cannot widen tools;
   - an appended system prompt stating the inbox/outbox convention;
   - `env`: the key, proxy variables, `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`, `DISABLE_TELEMETRY=1`.
5. Map the terminal SDK message to `{status, answer|category, diagnostic?, run_id, output_dir}` on stdout.
6. Exit with 0 (completed), 2 (delegation error) or 3 (invalid input or configuration).

Error categories are derived from SDK result subtypes and error types. The mapping is pinned in a table, which a unit test covers.

**Why:** the boundary is the container, not a DSH Host process. The manager's existing process-group timeout gives a hard wall clock.

**Alternative:** `dsh-subagent-claude-code`. Rejected per the Context above.

### D2. SB4 command allowlist

`manager/registry.json` sets SB4 to `{"mode":"allowlist","paths":["/opt/claude/claude-task"]}`. The `sandbox_run` tool stays in the `sb4` preset for consistency, but non-delegation commands get `command_not_allowed` from the manager. The `sb4` preset persona directs the agent to use `claude_delegate`.

**Effect:** Claude's own Bash tool can still run commands inside SB4 (that is its job), but nothing else can start processes there through the manager.

### D3. Tool policy file

`claude/policy.json` is mounted read-only at `/opt/claude/policy.json`:

```json
{"allowedTools":["Read","Write","Edit","Glob","Grep","Bash"],
 "disallowedTools":["WebFetch","WebSearch"],
 "maxTurnsCap":60}
```

Changing scope means editing this file and restarting SB4; no image rebuild is needed.

**Trade-off:** `Bash` inside SB4 can read the key file. This is accepted because egress is limited to `api.anthropic.com`, the key is Claude's own, and no other process can be started in SB4 (D2).

### D4. Secret wiring

The operator writes the real key to `secrets/anthropic-api-key` (git-ignored, 0644 inside the 0700 secrets directory, per change 2 design D6). It is declared as a Compose secret mounted only into `sb4-claude`. `scripts/gen-secrets.sh` never writes a key; it only creates an empty placeholder when the file is absent. This lets the stack start, and the entry point then reports `credential_missing`.

### D5. `claude_delegate` tool

The plugin config gains `tools: ["run","read","status","transfer"] | [... ,"claude"]`. The `sb4` preset row enables `claude`.

The tool:
- takes `task`, an optional `max_turns` and an optional `timeout_s` (default 900, maximum 3600);
- submits argv `["/opt/claude/claude-task"]` with stdin `{"task","max_turns"}`;
- polls the task until it finishes, using the existing client;
- parses the stdout JSON.

A non-JSON stdout or a `timed_out`/`cancelled` task status maps to a tool error that names the status. The output directory is returned so the agent can call `sandbox_read_file`.

### D6. Tests

- **Unit** (`node --test claude/test`): input validation, the error-category mapping table, the missing-key path. They use a stubbed `query()` injected via a module seam: the entry point imports `query` from one local `sdk.mjs` re-export.
- **Stack** (`tests/claude/`, pytest, macOS Podman):
  - SB4 allowlist rejection;
  - `credential_missing` with the placeholder secret;
  - Anthropic key absent from DSH, the manager, SB1–SB3, the repo, env files and images;
  - key absent from audit and results;
  - timeout cleanup (a delegation with `timeout_s: 5`, then `ps` in SB4 shows no leftover processes).
- **Live** (marked `requires_anthropic`, run when a key is present):
  - a task that reads an approved inbox file and writes `outbox/<run-id>/summary.md`, then is read back through the manager;
  - an invalid-key run → `auth_failed`;
  - a web-fetch request completes without a web tool.
- **DSH E2E:** extend `tests/dsh/E2E.md` with one `claude_delegate` prompt, and assert the audit record in `test_e2e_audit.py`.

## Risks / Trade-offs

- [SDK pre-1.0 API churn] → Exact pin plus lockfile. The facts above are re-checked on upgrade, and the unit mapping test fails on changed result shapes.
- [Claude Code may need endpoints beyond `api.anthropic.com`] → Non-essential traffic is disabled. If a live run fails on a blocked domain, the proxy log shows the domain, and it is added to `allow-sb4.txt` only after review.
- [Processes that `setsid` escape the process-group kill] → The timeout test checks for leftovers. If any remain, the runner kills all non-runner processes for the sandbox user on timeout (SB4 has no other workloads).
- [The key is readable by Claude's Bash tool] → Accepted (D3). Egress allowlist plus manager allowlist.

## Migration Plan

Additive. The SB4 image is rebuilt and the registry change requires a manager restart.

Rollback: revert the SB4 registry entry to `any`, remove the secret mount, and rebuild SB4. The `ws-claude` volume is untouched.
