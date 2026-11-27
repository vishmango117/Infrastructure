# Design

## Context

- Builds on `add-sandbox-foundation`: the naming contract (design D1), internal per-sandbox networks, the sandbox image on `python:3.12-slim` with user 10001, and the pytest harness driven by `COMPOSE`/`ENV_FILE`.
- The user chose a custom manager service over native DSH SSH providers. The handoff forbids exposing the container-runtime socket to agent-controlled workloads (§4.4).
- Scale: one operator, four sandboxes, low request rate.

## Goals / Non-Goals

**Goals:**
- Dispatch, results, file reads and transfers with no container-runtime socket anywhere in the stack.
- An HTTP contract stable enough for change 3's DSH plugin to code against.
- Testable with `curl`/pytest on macOS Podman.

**Non-Goals:**
- Streaming output, interactive PTYs, concurrency quotas per sandbox (the PID limit already bounds load).
- Web UI for approvals. Operator approvals use a CLI.
- Claude-specific behaviour (change 4 only configures SB4's command allowlist).

## Decisions

### D1. Runner inside each sandbox instead of a container-runtime socket in the manager

Each sandbox runs `manager/runner.py` (stdlib `ThreadingHTTPServer`, port 8700) under `tini`, as user 10001. The manager reaches it on that sandbox's network.

The runner:
- authenticates the manager with that sandbox's token;
- executes argv with `subprocess.Popen(start_new_session=True)` so timeouts and cancellation kill the whole process group;
- confines `cwd` and file paths with `realpath` under `/workspace`;
- caps captured output at 1 MiB per stream.

**Why:** no root-equivalent socket exists anywhere, and "stopped sandbox" naturally means the runner is unreachable, which produces `sandbox_unavailable`.

**Alternatives considered:**
- Manager with the Docker/Podman socket plus `exec`: root-equivalent, and the handoff warns against it.
- A socket-filtering proxy (e.g. docker-socket-proxy): still exposes `exec`, which equals full control of the sandbox, and adds a component.

**Accepted trade-off:** tasks run as the same UID as the runner, so a task can kill or read the runner (including its token). Both stay inside the same sandbox. The token only stops other networks' peers, and the only other peer is the manager.

### D2. Restart without a socket

The operator CLI calls the runner's `POST /v1/shutdown`. The runner exits, `tini` exits, and the `unless-stopped` restart policy starts the container again. The workspace is a volume, so it persists.

If the runner hangs, the operator restarts with `$COMPOSE restart <svc>` on the host (documented).

The runner reports a random `boot_id` in `/health`. The manager stores the `boot_id` at submission; if it changes, the task becomes `lost`.

### D3. Manager service

`manager/server.py` is a stdlib `ThreadingHTTPServer` on port 8600.

Networks:
- `net-control`: the only network DSH will share.
- `net-sb1`…`net-sb4`: to reach the runners.

The manager has no `net-egress` and no published host port. It uses the same hardening anchor as the sandboxes (non-root, read-only, `cap_drop: ALL`) and its own pinned image `images/manager/Containerfile`, built from the same base.

State:
- `manager-state` volume: SQLite (`sqlite3` stdlib) holding tasks and transfers, plus the `staging/` directory.
- `manager-logs` volume: JSONL audit log via `logging.handlers.RotatingFileHandler` (10 MB × 10).

Registry: `manager/registry.json`, mounted read-only. Each entry has `id`, `name`, `purpose`, `runner_url` and `command_policy` (`{"mode":"any"}` or `{"mode":"allowlist","paths":[...]}`). The manager validates it at startup and refuses to start unless it lists exactly SB1–SB4.

### D4. HTTP contract (consumed by change 3)

All requests require `Authorization: Bearer <client token>`. `X-DSH-Session` is optional; when present it is written to every audit record of that request. Bodies and errors are JSON; errors take the form `{"error":{"code","message"}}`.

| Method | Path | Body / query | Result |
|---|---|---|---|
| GET | `/v1/sandboxes` | – | `[{id,name,purpose,healthy}]` |
| GET | `/v1/sandboxes/{id}` | – | `{id,name,purpose,healthy,boot_id}` |
| POST | `/v1/sandboxes/{id}/tasks` | `{argv[], cwd?, stdin?, timeout_s?}` | `202 {task_id, sandbox}` |
| GET | `/v1/tasks/{task_id}` | – | `{task_id,sandbox,status,exit_code,stdout,stderr,stdout_truncated,stderr_truncated}` |
| POST | `/v1/tasks/{task_id}/cancel` | – | `{status}` |
| GET | `/v1/sandboxes/{id}/files` | `?path=` | raw bytes (`application/octet-stream`) |
| POST | `/v1/transfers` | `{source, path, target}` | `201 {transfer_id,status:"pending"}` |
| GET | `/v1/transfers/{id}` | – | `{transfer_id,status,reason?,sha256?}` |

Error codes: `unauthorized`, `unknown_sandbox`, `sandbox_unavailable`, `path_outside_workspace`, `command_not_allowed`, `invalid_transfer`, `invalid_request`, `not_found`, `too_large`.

Defaults (environment-configurable): `timeout_s` 600 (maximum 3600); file read limit 16 MiB; transfer limit 256 MiB.

The task API uses polling, not streaming. Change 3 polls `GET /v1/tasks/{id}` until the task reaches a terminal state.

### D5. Operator CLI

The operator runs `$COMPOSE exec sandbox-manager python -m manager.cli <cmd>`:
- `transfers list`
- `transfers approve <id>`
- `transfers reject <id>`
- `restart <SBn>`

Approval runs in the CLI process and shares SQLite with the server:
1. Read the file from the source runner into `staging/<id>`, enforcing the size limit and computing SHA-256.
2. `PUT` it to the target runner at `inbox/<id>/<name>`. The runner writes with `O_EXCL`.
3. Delete the staged copy in a `finally` block.
4. Audit the outcome.

**Why a CLI:** host shell access to `compose exec` is the operator's authority. DSH holds only the client token and cannot reach it.

### D6. Secrets

`scripts/gen-secrets.sh` writes random tokens (`openssl rand -hex 32`) to `secrets/`, which is git-ignored. The directory is mode 0700 and the files 0644. Compose file secrets outside Swarm are bind mounts that keep host ownership and mode, so a 0600 file would be unreadable by container UID 10001 on rootful Docker (owner root) and on rootless Podman (the host user maps to container root). The 0700 directory protects the files on the host, and each container sees only its own secrets. They are mounted at `/run/secrets/*`:
- each runner gets only its own `runner-token-sbN`;
- the manager gets all four plus `client-token`;
- change 3 mounts `client-token` into DSH.

No tokens are kept in environment variables or images.

### D7. Tests

Unit tests in `tests/manager/unit/` (no containers) cover:
- path confinement, including symlink escape;
- registry validation;
- command-policy checks;
- output capping.

Integration tests in `tests/manager/` run against the live stack. They call the API from a short-lived `curlimages/curl` (pinned) container on `net-control`, so no host port is needed. For operator actions they use `$COMPOSE exec sandbox-manager python -m manager.cli`.

## Risks / Trade-offs

- [Polling adds latency, and long tasks keep the DSH tool call open] → Acceptable for a single operator. Streaming can be added later behind the same task ID.
- [In-memory runner task table loses running tasks on restart] → Reported as `lost`; results of finished tasks are persisted by the manager when it fetches them.
- [SQLite shared between the server and CLI processes] → WAL mode with short transactions; low contention at this scale.
- [Podman restart-policy behaviour on PID 1 exit] → A task verifies the D2 restart flow on macOS Podman before relying on it.
- [Manager compromise gives access to all four runners] → The manager has no egress, no host port, a read-only root and no runtime socket. Its only input is authenticated HTTP from `net-control`.

## Migration Plan

Additive to change 1. The sandbox default command changes from `sleep infinity` to the runner; workspaces are untouched.

Rollback: revert `compose.yaml` to change 1's revision and `up -d`. The volumes `manager-state` and `manager-logs` can be left in place.
