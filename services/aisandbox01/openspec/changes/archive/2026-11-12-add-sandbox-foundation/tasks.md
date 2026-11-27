# Tasks

## 1. Host prerequisites (macOS Podman)

- [x] 1.1 Confirm Podman Desktop uses the Docker Compose v2 provider and the Podman machine has at least 8 GB memory. Verify that `podman compose version` reports Docker Compose v2 and that `podman machine inspect` shows the memory.
- [x] 1.2 Record the Podman, Compose and machine versions in `README.md` under "Verified hosts". Verify the section exists with real version strings.
- [x] 1.3 Add a `private-ipv4` regex allowlist to the parent `.gitleaks.toml` that matches exactly `10.0.0.0/8`, `172.16.0.0/12` and `192.168.0.0/16` (design D9). Verify that `gitleaks` with the generated config passes on a file containing only those three strings, and still fails on RFC 1918 host addresses (one in each of the 10/8 and 192.168/16 ranges).

## 2. Sandbox image

- [x] 2.1 Write `images/sandbox/Containerfile`: `python:3.12-slim` pinned by multi-arch index digest, user `sandbox` 10001:10001, `tini`/`git`/`curl`/`ca-certificates`, and a `VARIANT` build arg adding SB3 (`build-essential`, Node LTS) and SB4 (Node LTS) extras. Verify `podman build` succeeds for all three variants.
- [x] 2.2 Verify that no setuid helpers usable for escalation (`su`, `sudo`) are present, or that they are inert under `no-new-privileges`. Check with `find / -perm -4000` inside the built image and record the result in a comment in the Containerfile.

## 3. Compose stack

- [x] 3.1 Write `compose.yaml` with project name `dsh`, the `x-sandbox` hardening anchor (design D4), and the four sandbox services, networks, subnets and volumes from design D1. Verify `$COMPOSE --env-file env/macos-podman.env config` renders without errors.
- [x] 3.2 Write `env/macos-podman.env.example` and `env/ubuntu.env.example` with `SBn_MEM`, `SBn_CPUS`, `PIDS_LIMIT` and `INFERENCE_HOST` (design D6/D7), then copy the macOS one to `env/macos-podman.env`. Use the handoff §8 values for Ubuntu. Verify that `config` output shows the per-host limits and that `git check-ignore` ignores the copies but not the examples.
- [x] 3.3 Bring the stack up on macOS Podman. Verify `$COMPOSE ps` shows four sandboxes running with restart policy `unless-stopped`.

## 4. Egress proxy

- [x] 4.1 Add `proxy/squid.conf`, `proxy/allow-sb3.txt` (pypi.org, files.pythonhosted.org, registry.npmjs.org, github.com, codeload.github.com, objects.githubusercontent.com) and `proxy/allow-sb4.txt` (api.anthropic.com). Configure the private-destination deny and the source-subnet ACLs per design D5. Verify `squid -k parse` succeeds inside the proxy container.
- [x] 4.2 Add the `egress-proxy` service (pinned multi-arch image, read-only, tmpfs spool/run, attached to `net-sb1`…`net-sb4` and `net-egress`, `extra_hosts` host-gateway) and set `HTTP(S)_PROXY`/`NO_PROXY` on sandboxes. Verify `curl -sI https://example.com` from SB2 returns 200.
- [x] 4.3 Verify `INFERENCE_HOST` resolves from the proxy on macOS Podman (`getent hosts host.containers.internal`) and record the result in the README.

## 5. Acceptance suite

- [x] 5.1 Create `tests/requirements.txt` (pytest) and `tests/conftest.py` with `COMPOSE`/`ENV_FILE` handling and an `exec_in(service, argv)` helper. Verify `pytest --collect-only tests` succeeds.
- [x] 5.2 Write `tests/foundation/test_environments.py` covering every `sandbox-environments` scenario. Verify it passes on macOS Podman. Mark any scenario the Podman VM cannot enforce as `ubuntu_only`, with the reason, for change 5.
- [x] 5.3 Write `tests/foundation/test_egress.py` covering every `sandbox-egress` scenario. Use the 403-vs-non-403 check for SB1 inference and SB4 Anthropic so live upstreams are not required. Verify it passes on macOS Podman.
- [x] 5.4 Write the persistence tests: write files, `down` (no `-v`) and `up`; install a `pip --user` package in SB3 and recreate it; kill PID 1 and observe the restart. Verify they pass on macOS Podman.

## 6. Documentation

- [x] 6.1 Write `README.md` per the services convention: purpose, the sandbox table, deployment commands for both hosts, networks/ports, volumes, access controls, the egress policy, the `down -v` warning, and how to run the acceptance suite. Verify every command in it runs as written on macOS Podman.

## 7. Phase gate

- [x] 7.1 Run the full `tests/foundation` suite on macOS Podman from a clean `down -v` state and record the pass summary and versions in `README.md` "Verified hosts". Verify zero failures; `ubuntu_only` skips are listed explicitly.
