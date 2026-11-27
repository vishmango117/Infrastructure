# Tasks

## 1. Claude runtime in SB4

- [ ] 1.1 Add `claude/package.json` and the committed lockfile pinning `@anthropic-ai/claude-agent-sdk` to an exact version. Re-check the option names and `PermissionMode` values from design Context against that version's `sdk.d.ts`, and record the result in `docs/claude-verified-facts.md`. Verify `npm ci` installs the `linux-arm64` payload in the SB4 build on macOS Podman.
- [ ] 1.2 Implement `claude/claude-task.mjs` and `claude/sdk.mjs` per design D1, with the category mapping table. Install it as `/opt/claude/claude-task` in the SB4 variant of `images/sandbox/Containerfile`. Verify `node --test claude/test` passes (input validation, mapping table, missing key) inside the SB4 image.
- [ ] 1.3 Add `claude/policy.json` (design D3), mounted read-only into SB4. Verify the entry point refuses to start with category `sdk_error` and a clear diagnostic if the policy file is missing or invalid.

## 2. Credentials and manager policy

- [ ] 2.1 Make `scripts/gen-secrets.sh` create an empty `secrets/anthropic-api-key` placeholder only when it is absent, and declare it as a Compose secret mounted only into `sb4-claude` (design D4). Verify `inspect` shows the secret only on SB4.
- [ ] 2.2 Set SB4's `command_policy` to the allowlist in `manager/registry.json` (design D2) and restart the manager. Verify a `sh -c id` task to SB4 returns `command_not_allowed`.

## 3. DSH tool

- [ ] 3.1 Add `claude_delegate` to `dsh-plugin/` behind the `tools` config option (design D5), enable it in the `sb4` preset row, and update the `sb4` persona. Verify that the plugin unit tests cover stdin shape, JSON result parsing, non-JSON stdout, the `timed_out` mapping and the absence of sandbox/credential parameters, and that they pass.

## 4. Stack tests (macOS Podman)

- [ ] 4.1 Write `tests/claude/test_policy_and_credentials.py`:
  - SB4 allowlist rejection is audited;
  - `credential_missing` with the placeholder;
  - the Anthropic key (when present) is absent from DSH, the manager, SB1–SB3, the repo, env files, images, audit records and results.
  Verify it passes on macOS Podman.
- [ ] 4.2 Write `tests/claude/test_timeout.py`: a delegation with `timeout_s: 5` against a stubbed slow run ends `timed_out`, and no process from the run remains in SB4. Verify it passes on macOS Podman. If processes leak, implement the D3-risk fallback in the runner and re-verify.
- [ ] 4.3 Write `tests/claude/test_live.py` (`requires_anthropic`):
  - inbox file → `outbox/<run-id>/summary.md` read back through the manager;
  - a web-fetch request completes without a web tool;
  - `auth_failed` with a deliberately invalid key.
  Verify it passes on macOS Podman with a real key, and record any extra domains needed from the proxy log.

## 5. DSH end-to-end

- [ ] 5.1 Add a `claude_delegate` step to `tests/dsh/E2E.md` and a matching assertion to `test_e2e_audit.py`. Verify both pass on macOS Podman.

## 6. Documentation

- [ ] 6.1 Extend `README.md` with Claude delegation:
  - creating the key secret;
  - the tool policy file;
  - the inbox/outbox workflow, including transfer approval;
  - timeouts and failure categories;
  - why the DSH Claude Code provider is not used.
  Verify each documented command runs as written on macOS Podman.

## 7. Phase gate

- [ ] 7.1 From `down -v`, run `pytest tests/foundation tests/manager tests/dsh tests/claude`, E2E.md and `test_e2e_audit.py` on macOS Podman with LM Studio, the DeepSeek key and the Anthropic key configured. Record the pass summary and the SDK version in README "Verified hosts". Verify zero failures.
