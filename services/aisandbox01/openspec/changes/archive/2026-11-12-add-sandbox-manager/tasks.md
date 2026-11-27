# Tasks

## 1. Secrets and registry

- [x] 1.1 Add `scripts/gen-secrets.sh` (idempotent; writes `client-token` and `runner-token-sb1..4`; directory 0700, files 0644 per design D6; `SECRETS_DIR` overridable) and add `secrets/` to `.gitignore`. Verify that running it twice keeps the existing tokens, that `git status` does not list `secrets/`, and that each runner can read its token on macOS Podman.
- [x] 1.2 Add `manager/registry.json` with SB1–SB4, `runner_url`s and `command_policy` set to `any` for all four (SB4's allowlist arrives in change 4). Verify the startup validation unit test rejects a registry with three or five entries.

## 2. Runner

- [x] 2.1 Implement `manager/runner.py` (design D1/D2): `/health` with `boot_id`, task start/status/cancel, file GET/PUT with `realpath` confinement and `O_EXCL` writes, `/v1/shutdown`, token auth, process-group kill on timeout/cancel, and 1 MiB output caps. Verify the unit tests for confinement (including symlink escape), output capping and timeout pass.
- [x] 2.2 Make the runner the sandbox image's default command under `tini`, and add a Compose healthcheck calling `/health`. Verify `$COMPOSE ps` shows all four sandboxes `healthy` on macOS Podman.
- [x] 2.3 Verify the D2 restart flow on macOS Podman: `POST /v1/shutdown` → the container restarts automatically → a new `boot_id` is reported and the workspace content is unchanged. Record the observed Podman behaviour in the README.

## 3. Manager service

- [x] 3.1 Implement `manager/server.py` per design D3/D4: registry load and validation, client-token auth, unknown-ID rejection, health-gated dispatch, task binding persisted in SQLite (WAL), result polling with `lost` detection via `boot_id`, cancellation, bounded file reads, and transfer request creation. Verify the unit tests for registry, command policy and error-code mapping pass.
- [x] 3.2 Implement the audit log (JSONL, `RotatingFileHandler`, fields per spec) on the `manager-logs` volume. Verify a unit test asserts one record per event type, with `X-DSH-Session` propagated.
- [x] 3.3 Add `images/manager/Containerfile` and the `sandbox-manager` service (hardening anchor, `net-control` plus `net-sb1..4`, no host port, secrets, `manager-state`/`manager-logs` volumes, healthcheck). Verify `$COMPOSE ps` shows it `healthy` and `inspect` shows no runtime socket mount.

## 4. Operator CLI and file exchange

- [x] 4.1 Implement `manager/cli.py` (`transfers list|approve|reject`, `restart SBn`) per design D5, with staging cleanup in `finally` and SHA-256 recorded. Verify the unit tests cover approve, reject, source-missing and too-large paths and leave staging empty.

## 5. Integration tests (macOS Podman)

- [x] 5.1 Add a `tests/manager/conftest.py` fixture that calls the API from a pinned `curlimages/curl` container on `net-control`. Verify a smoke test lists SB1–SB4.
- [x] 5.2 Write `tests/manager/test_manager.py` covering every `sandbox-manager` scenario, including a stopped-SB3 dispatch failure, a restart via the CLI, and audit-log persistence across manager recreation. Verify it passes on macOS Podman.
- [x] 5.3 Write `tests/manager/test_exchange.py` covering every `sandbox-file-exchange` scenario (pending, approve, reject, client cannot approve, checksum match, source removed, oversized, staging empty). Verify it passes on macOS Podman.

## 6. Documentation

- [x] 6.1 Extend `README.md` with the manager section: the API table (design D4), operator CLI commands, secret generation, transfer workflow, restart procedure (including the `$COMPOSE restart` fallback) and audit log location. Verify each documented command runs as written on macOS Podman.

## 7. Phase gate

- [x] 7.1 From `down -v`, run `scripts/gen-secrets.sh`, bring up the stack, and run `pytest tests/foundation tests/manager` on macOS Podman. Record the pass summary in README "Verified hosts". Verify zero failures; any `ubuntu_only` skips are listed.
