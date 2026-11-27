# aisandbox01: DSH multi-sandbox deployment

Four persistent, isolated sandbox containers for DeepSeek Harness (DSH) agents, plus an egress proxy that enforces each sandbox's outbound policy. The same `compose.yaml` runs on Podman Desktop (macOS, verification) and Docker Engine (Ubuntu, production). Planning and specs live in `openspec/changes/`.

## Sandboxes

| ID | Service | Purpose | Workspace volume | Outbound access |
|---|---|---|---|---|
| SB1 | `sb1-general` | Routine private work | `ws-general` | Inference endpoint (LM Studio, port 1234) only |
| SB2 | `sb2-research` | Web research, downloaded files | `ws-research` | Public internet |
| SB3 | `sb3-development` | Builds, packages, tests | `ws-development`, home `home-development` | Package registries in `proxy/allow-sb3.txt` |
| SB4 | `sb4-claude` | Claude delegated agent | `ws-claude` | Anthropic API in `proxy/allow-sb4.txt` |
| SB5 | `sb5-strata` | Strata inference box over the host's Tailscale | `ws-strata` | Public internet via Squid **and** a direct leg to the host forwarder (see below) |

Every sandbox except SB5 has only an internal network and reaches the outside through Squid. SB5 adds
`net-egress` so it can dial the host's tailnet forwarder; that leg also bypasses Squid for anything that
ignores the proxy variables, so treat SB5 as the least isolated sandbox.

Every sandbox:
- runs as UID 10001 with all capabilities dropped and `no-new-privileges`;
- has a read-only root filesystem;
- has a 512 MB `noexec` `/tmp`;
- has memory, CPU and PID limits from the env file;
- has no GPU devices, no container-runtime socket and no host bind mounts;
- restarts automatically unless stopped by the operator.

The workspace is mounted at `/workspace`. SB3's `/home/sandbox` is persistent, so user-level installs survive recreation (`pip install --user`, npm global prefix). System packages need an image rebuild.

## Deployment

The examples below use `COMPOSE="podman compose"` on macOS and `COMPOSE="docker compose"` on Ubuntu.

### macOS (Podman Desktop)

Prerequisites:
- Podman Desktop with the Docker Compose v2 provider: `podman compose version` must report Docker Compose v2.
- A Podman machine with at least 8 GB memory.

```sh
scripts/podman-machine-setup.sh                      # one-time, idempotent; see "Host prerequisites"
cp env/macos-podman.env.example env/macos-podman.env # gitignored; adjust if needed
podman compose --env-file env/macos-podman.env up -d --build
podman compose --env-file env/macos-podman.env ps
```

### SSO in front of DSH

DSH is reached through Keycloak + oauth2-proxy, not directly: the DSH port is unpublished and the proxy is
the only door. On the macOS host the dev harness adds Keycloak and the proxy:

```sh
podman compose -f compose.yaml -f compose.sso-dev.yaml --env-file env/macos-podman.env up -d
```

- Browser entry: <http://localhost:8443/> — dev user `operator` / `operator`, Keycloak admin `admin` / `admin` on <http://localhost:18081/>.
- After sign-in the launch-token exchange happens server-side in `token-gate`; the token never enters a browser URL or a log.
- The harness runs plain HTTP on purpose: browsers refuse cookies from an origin whose certificate they do not trust. The production profile keeps TLS on both legs (`DSH_TLS_*`, `--cookie-secure`).

The harness carries fixed dev credentials and `start-dev`; it is never a production artifact.

**Reaching it from another device (LAN or VPN).** The redirect follows the caller: oauth2-proxy derives the
callback from the request authority, and the Keycloak realm registers every authority listed in `SSO_HOSTS`.

```sh
SSO_HOST=<tailnet-ip>                                       # Keycloak issuer/login authority (see below)
SSO_HOSTS=<tailnet-ip>,<lan-ip>,localhost          # entry URLs whose callbacks are registered
SSO_BIND=0.0.0.0                                         # host interfaces the ports bind to
```

- Entry `http://<any SSO_HOSTS value>:8443/` keeps that authority through login and lands on
  `<that authority>/index.html`; each host keeps its own session cookie.
- What cannot vary is the **issuer**: tokens carry one `iss`, and oauth2-proxy validates the single
  `--oidc-issuer-url` (here `http://$SSO_HOST:18081`). Keycloak also advertises that one browser URL. A
  client that cannot reach `SSO_HOST:18081` cannot log in, no matter which entry URL it started from.
  - Both networks: use a DNS name that resolves to the LAN address via local DNS and to the tailnet address
    via Tailscale split DNS, and set both `SSO_HOST` and `SSO_HOSTS` to that name.
  - One network at a time: set `SSO_HOST` to the address those clients use.
- Verified on this host: `localhost`, the LAN address and the tailnet address each log in and load the UI,
  staying on their own authority.
- Reachable: `8443` (SSO + UI), `18081` (Keycloak) and `47832` (strata forwarder). DSH on `3080` and the
  manager on `8600` stay unpublished by design.
- **This exposes fixed dev credentials over plain HTTP.** Keep it on a trusted tailnet/LAN, or use the
  production profile (`add-ubuntu-production-deployment`) with a real certificate and firewall.

## Networks and ports

| Network | Type | Subnet | Members |
|---|---|---|---|
| `net-sb1`…`net-sb5` | internal (no route out) | `198.18.1.0/24`…`198.18.5.0/24` | one sandbox each + `egress-proxy` |
| `net-egress` | bridged | runtime-assigned | `egress-proxy`, `oauth2-proxy`, `keycloak`, `sb5-strata` |
| `net-proxy` | internal (no route out) | `198.19.0.0/24` | `dsh` (`.10`), `oauth2-proxy`, `token-gate`, `keycloak` |

DSH publishes no host port: the proxy reaches it on `net-proxy` and forwards the browser `Host`. The dev SSO
harness publishes `127.0.0.1:8443` (proxy) and `127.0.0.1:18081` (Keycloak) only. `oauth2-proxy` and Keycloak
also join `net-egress`: they need egress, and Podman only proxies a published port for a container that has a
bridged network. Container subnets use the RFC 2544 range `198.18.0.0/15`, so they cannot collide with LAN or VPN routes and satisfy this repo's no-private-IP publication rule.

## Egress policy

Sandboxes reach the outside only through `egress-proxy:3128` (Squid). `HTTP_PROXY` and `HTTPS_PROXY` are preset. Squid identifies the sandbox by source subnet and applies the table above. For every sandbox it denies these destinations:
- loopback, link-local and cloud metadata;
- RFC 1918 LAN ranges;
- CGNAT/VPN `100.64.0.0/10` (Tailscale);
- container networks;
- IPv6 local ranges.

The only proxy exceptions are SB1's access to the inference host on port 1234 and SB5's direct leg to the
host forwarder (no proxy, `host.docker.internal`).

Only HTTP and HTTPS (CONNECT on 443) are proxied. Git over SSH and raw TCP are impossible by design; SB3 uses HTTPS remotes. Denied requests return HTTP 403 with `X-Squid-Error: ERR_ACCESS_DENIED`. Every request is logged to the proxy's stdout:

```sh
$COMPOSE --env-file env/<host>.env logs egress-proxy
```

To change an allowlist, edit `proxy/allow-sb3.txt` or `proxy/allow-sb4.txt`, then restart the proxy:

```sh
$COMPOSE --env-file env/<host>.env restart egress-proxy
```

## Sandbox manager

`sandbox-manager` is the only path from an agent to a sandbox. It holds no container-runtime socket, publishes no host port, and is reachable only on `net-control`. Work reaches a sandbox through that sandbox's **runner** (port 8700, per-sandbox bearer token), which executes commands confined to `/workspace` and serves bounded file I/O.

### Secrets

```sh
scripts/gen-secrets.sh          # idempotent; writes secrets/ (dir 0700, files 0644, git-ignored)
```

| Secret | Read by |
|---|---|
| `client-token` | manager (and, from the next change, DSH) |
| `runner-token-sb1` … `runner-token-sb5` | that sandbox's runner and the manager |

Files are 0644 inside a 0700 directory because Compose file secrets keep host ownership and mode, so container UID 10001 must be able to read them; the directory keeps them private on the host. Each container sees only its own secrets. Set `SECRETS_DIR` to place them elsewhere (used in change 5).

### API

Every `/v1` request needs `Authorization: Bearer <client-token>`. `X-DSH-Session` is optional and is copied into every audit record for that request. Errors are JSON: `{"error":{"code","message"}}`.

| Method | Path | Body / query | Result |
|---|---|---|---|
| GET | `/v1/sandboxes` | – | `[{id,name,purpose,healthy,boot_id}]` |
| GET | `/v1/sandboxes/{id}` | – | `{id,name,purpose,healthy,boot_id}` |
| POST | `/v1/sandboxes/{id}/tasks` | `{argv[], cwd?, stdin?, timeout_s?}` | `202 {task_id, sandbox}` |
| GET | `/v1/tasks/{task_id}` | – | `{task_id,sandbox,status,exit_code,stdout,stderr,stdout_truncated,stderr_truncated}` |
| POST | `/v1/tasks/{task_id}/cancel` | – | `{status}` |
| GET | `/v1/sandboxes/{id}/files` | `?path=` | raw bytes |
| POST | `/v1/transfers` | `{source, path, target}` | `201 {transfer_id, status:"pending"}` |
| GET | `/v1/transfers/{id}` | – | `{transfer_id,status,reason?,sha256?,size?,source,target,path}` |
| GET | `/healthz` | – | `{status:"ok"}` (no token; container healthcheck) |

Statuses: `running`, `succeeded`, `failed`, `timed_out`, `cancelled`, `lost`. Error codes: `unauthorized` (401), `command_not_allowed` (403), `not_found` / `unknown_sandbox` (404), `path_outside_workspace` / `invalid_transfer` / `invalid_request` (400), `too_large` (413), `sandbox_unavailable` (503).

Defaults: task timeout 600 s (maximum 3600), file read limit 16 MiB, transfer limit 256 MiB (`MAX_TRANSFER_BYTES`). Health is checked before every dispatch; a stopped sandbox returns `sandbox_unavailable` and the task is not sent anywhere else.

### Operator actions

Only the host shell can approve transfers or restart sandboxes; the HTTP API cannot.

```sh
$COMPOSE --env-file env/<host>.env exec sandbox-manager python -m manager.cli transfers list
$COMPOSE --env-file env/<host>.env exec sandbox-manager python -m manager.cli transfers approve <transfer-id>
$COMPOSE --env-file env/<host>.env exec sandbox-manager python -m manager.cli transfers reject <transfer-id>
$COMPOSE --env-file env/<host>.env exec sandbox-manager python -m manager.cli restart SB1
```

### File transfers

1. A client requests a transfer (`POST /v1/transfers`); it is recorded as `pending` and nothing is copied.
2. The operator approves or rejects it with the CLI.
3. Approval reads the file from the source runner, records its SHA-256, writes it to `/workspace/inbox/<transfer-id>/<name>` in the target sandbox (exclusive create), and deletes the staged copy. Status becomes `delivered`, or `failed` with `source_missing`, `too_large` or the runner's error code.

No sandbox ever gets read or write access to another sandbox's workspace.

### Restarting a sandbox

`manager.cli restart SBn` asks the runner to exit. `tini` exits with it, the `unless-stopped` policy restarts the container, and the runner reports a new `boot_id`; a task still running becomes `lost`. The workspace is a volume, so it persists. Observed on macOS Podman 5.8.5: the CLI returns immediately, the container is back with a new `boot_id` in about two seconds, and a file written before the restart is unchanged. If a runner does not respond, use the host fallback:

```sh
$COMPOSE --env-file env/<host>.env restart sb1-general
```

### Audit log

`/logs/audit.jsonl` on the `dsh_manager-logs` volume: one JSON object per line with `ts`, `event`, `sandbox`, `task_id` or `transfer_id`, `session` (when supplied) and `outcome`. Task, rejection, access-denial, transfer, authentication and restart events are recorded. The manager rotates it at 10 MB × 10 files; the CLI appends to the same file.

```sh
$COMPOSE --env-file env/<host>.env exec -T sandbox-manager cat /logs/audit.jsonl
```

## DSH orchestrator

The `dsh` service runs DeepSeek Harness (`web` profile) with a repo-owned overlay. It is not a sandbox: it
has no execution tools, no container-runtime socket and is attached only to `net-control` and `net-egress`.

Pinned release: **`@deepseek-ai/dsh@0.2.2-rc.1`** (node 24). DSH is a developer preview, so an upgrade means
changing the pin in `images/dsh/Containerfile`, re-checking every line of `docs/dsh-verified-facts.md'
against the new release, and rerunning the whole suite.

### Opening the UI

Open the SSO entry (`http://localhost:8443/` with the dev harness, `https://<authority>/` in production) and
sign in with the Keycloak account. The first visit completes DSH's launch-token exchange in the proxy chain and
sets the session cookie; the token never appears in the browser URL, in a body or in a log.

Recovery path: startup prints a URL carrying a one-time launch token, which can be used over an SSH tunnel when
the proxy is down. The token never appears in the model context.

Workspaces: **Add workspace → projects** opens the writable directory; "New folder" there succeeds. The
container's home root is read-only by design, so the directory picker's Home listing is only for navigation.

```sh
$COMPOSE --env-file env/<host>.env logs dsh | grep 'dsh web:'
```

Open that URL, accept the preview notice, and in a new session click **Choose workspace** (accept the
default) before composing; DSH needs a workspace before it starts a session. `DSH_PUBLIC_URL` and `DSH_TRUSTED_HOSTS` must name the authority clients use, because the browser-trust
fence refuses any authority it does not name; the forwarded `Host` must match too. The dev harness uses
`localhost:8443`, the production rollout its public authority (`add-ubuntu-production-deployment`, design D7).

`DSH_BIND` chooses the published interface: `127.0.0.1` on the macOS test host, `0.0.0.0` on Ubuntu with
the host firewall limiting source ranges.

### Choosing a sandbox

Each session picks a preset. There is one option per sandbox and a default with no tools:

| Preset | Tools |
|---|---|
| Select a sandbox (default) | none |
| SB1 General, SB2 Research, SB3 Development, SB4 Claude, SB5 Strata | `sandbox_run`, `sandbox_read_file`, `sandbox_status`, `sandbox_request_transfer`, todo, ask-user |

The binding lives in plugin configuration, not in a tool argument, so the model cannot move execution to
another sandbox. A stopped sandbox fails with `SANDBOX_UNAVAILABLE`; nothing is retried elsewhere. The
shipped `standard`, `ptc`, `minimal` and `cordis` presets remain selectable but are emptied, because they
mount local shell/file tools inside the orchestrator.

The overlay is applied as the last layer (`--patch /run/dsh/sandbox.patch.yml`), so edits made in the
Agent settings page cannot re-enable those tools. Change `dsh-profile/sandbox.patch.yml.tmpl` and rebuild
instead.

### Models

- **LM Studio** — the `lmstudio` route uses `http://$INFERENCE_HOST:1234/v1` and the ids in
  `LMSTUDIO_MODELS`. LM Studio runs on the host, outside every container. The adapter requires a
  credential reference even though LM Studio ignores authorization, so the service sets
  `LMSTUDIO_API_KEY=lm-studio` — a placeholder, not a secret. A newly loaded model can take a minute
  for its first reply.
- **Strata** — the `strata` route uses `STRATA_BASE_URL` (default
  `http://host.docker.internal:47832/v1`, the host tailnet forwarder; see "Strata over the host's
  Tailscale") and the ids in `STRATA_MODELS` (default `deepseek-v4.1-flash-ista-das-coder`). The API key
  comes from `STRATA_API_KEY` in the env file via `apiKeyEnv`, so it is not baked into the overlay.
- **DeepSeek API** — store the key in the DSH credentials settings. It is written to
  `$DSH_HOME/.credentials.yaml` (mode 0600, on the `dsh-home` volume); it is never placed in Compose, env
  files, images or sandboxes.

Provider selection is per session and remembered; a fresh session starts from the composition default (`deepseek-official` / `deepseek-flash`). DSH does not fall back to another provider. If LM Studio is down, requests
to an LM Studio model fail visibly.

### Plugin and profile layout

`dsh-plugin/` is installed into `$DSH_HOME/profiles/web/node_modules/@dsh-local/sandbox-dispatch` with
`@deepseek-ai` symlinks to the pinned install (DSH resolves plugin names from the profile directory). The
entrypoint (`dsh-profile/render.mjs`) re-seeds that directory when missing, renders the overlay, binds the
container's static address on `net-egress` and starts DSH.

## Persistent data

| Volume | Content |
|---|---|
| `dsh_ws-general`, `dsh_ws-research`, `dsh_ws-development`, `dsh_ws-claude` | Sandbox workspaces |
| `dsh_home-development` | SB3 home (user-level toolchains, package caches) |
| `dsh_manager-state` | Manager SQLite state (tasks, transfers) and transfer staging |
| `dsh_manager-logs` | Manager audit log (`audit.jsonl`) |
| `dsh-home` | DSH profile, sessions and credential store (`.credentials.yaml`) |
| `./projects` (bind mount) | DSH workspaces the UI can write to: the container rootfs is read-only, so a folder created outside this directory fails with `EROFS`. Must be writable by uid 10002 on a Linux host. |

Container state outside these volumes is recreated from the pinned images. Container logs use `json-file` rotation (10 MB × 5 per service).

## Images

Base images are pinned by multi-arch index digest (amd64 + arm64):
- `python:3.12-slim-bookworm`;
- `node:24-bookworm-slim` (Node LTS for SB3/SB4);
- `ubuntu/squid:6.6-24.04_beta`.

The sandbox image (`images/sandbox/Containerfile`) is built locally on each host, and its `VARIANT` build arg selects `general`, `development` or `claude`. Setuid/setgid bits are stripped. To update, change the digests and rerun the acceptance suite.

## Acceptance suite

```sh
python3 -m venv .venv && .venv/bin/pip install -r tests/requirements.txt
.venv/bin/pytest tests/foundation                                   # macOS defaults
HOST=ubuntu COMPOSE="docker compose" ENV_FILE=env/ubuntu.env .venv/bin/pytest tests/foundation
```

The suite starts the stack if needed and asserts behaviour from inside the containers. `test_persistence.py` runs `down` (never `-v`) and `up`. Tests marked `ubuntu_only` are skipped on macOS.

`tests/manager` drives the manager API from a pinned `curlimages/curl` container on `net-control`, because the manager publishes no host port. `tests/manager/unit` needs no containers.

```sh
.venv/bin/pytest tests/manager/unit      # pure logic: confinement, registry, policy, runner, CLI
.venv/bin/pytest tests/manager           # live stack
```

## Access controls

- No container-runtime socket in any container. The operator manages the stack from the host shell.
- Sandboxes cannot reach each other, the host or the LAN/VPN (proxy deny list plus the host isolation rule).
- Agents reach sandboxes only through the manager. Its API requires a bearer token; approving transfers and restarting sandboxes needs host shell access.
- Runner tokens are readable by processes inside their own sandbox by design (same UID); they only stop other networks' peers.

## Verified hosts

| Host | Component | Version / result |
|---|---|---|
| macOS 27.0.1 (arm64) | Podman | 5.8.5 |
| | Compose provider | Docker Compose v2.39.2 (via `podman compose`) |
| | Podman machine | `podman-machine-default`, applehv, rootful, 4 CPUs, 15258 MiB, kernel 6.12.13-200.fc41.aarch64, cgroup v2, netavark |
| | Inference host | `host.containers.internal` resolves from `egress-proxy` and reaches the Mac after `scripts/podman-machine-setup.sh` |
| | Foundation phase gate (2026-11-12) | `pytest tests/foundation` from a clean `down -v`: **74 passed, 0 failed, 0 skipped** (no `ubuntu_only` skips needed; PID limits are enforced in the Podman VM) |
| | Manager phase gate (2026-11-12) | `pytest tests/foundation tests/manager` from a clean `down -v`: **164 passed, 0 failed, 0 skipped** (65 unit tests need no containers; 25 live manager tests run from a pinned curl container on `net-control`) |
| | DSH phase gate (2026-11-13) | `pytest tests/foundation tests/manager tests/dsh` from a clean `down -v`: **203 passed, 5 skipped** (the skips are the E2E audit assertions before the operator run). After running `tests/dsh/E2E.md`: `test_e2e_audit.py` **5 passed**. DSH `0.2.2-rc.1`; DeepSeek `deepseek-flash` and LM Studio `qwen3.8-27b` both answered |
