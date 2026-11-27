# Design

## Context

- The repo is greenfield: only OpenSpec scaffolding exists. Sibling `Infrastructure/services/*` READMEs set the convention that every service documents its deployment, ports, persistent data, backups, update/rollback procedure and access controls.
- There are two targets:
  - Verification: Podman Desktop on macOS (arm64; Podman runs containers in a Linux VM; rootless by default).
  - Deployment: Docker Engine on Ubuntu (amd64 assumed; RTX 5090 host).
- The handoff requires hardening and isolation (§4) and the resource table (§8). It also requires that nothing assumes DSH features exist.
- This change has no manager or DSH. Sandboxes idle until change 2 adds the runner.

## Goals / Non-Goals

**Goals:**
- One Compose file that runs identically on both hosts. The only differences are values in an environment file.
- Isolation and egress policy that later changes inherit without modification.
- An acceptance suite runnable on macOS Podman that proves the specs before the next change starts.

**Non-Goals:**
- Task execution, health endpoints, or any API inside sandboxes (change 2).
- DSH, model providers, credentials (changes 3–4).
- Ubuntu firewall, backups, log shipping (change 5).
- A dedicated logging service: runtime log drivers with rotation are sufficient.

## Decisions

### D1. Shared naming contract (used by all five changes)

| Item | Name |
|---|---|
| Compose project | `dsh` |
| Sandbox services | `sb1-general`, `sb2-research`, `sb3-development`, `sb4-claude` |
| Sandbox networks (internal) | `net-sb1`…`net-sb4`, fixed subnets `198.18.1.0/24`…`198.18.4.0/24` |
| Egress network (non-internal) | `net-egress` |
| Control network (internal, change 2+) | `net-control` |
| Workspace volumes | `ws-general`, `ws-research`, `ws-development`, `ws-claude` |
| SB3 home volume | `home-development` |
| Sandbox user | `sandbox`, UID/GID 10001 |
| Proxy service / port | `egress-proxy` / 3128 |

**Why fixed subnets:** the proxy identifies sandboxes by source subnet. Both netavark (Podman) and Docker honour `ipam.config.subnet`.

**Alternative:** separate proxy instances per sandbox. Rejected: four configs and four containers for the same result.

### D2. Named volumes, not `/opt/dsh` bind mounts

All persistent data uses named volumes.

**Why:** rootless Podman on macOS remaps UIDs, and bind mounts through the VM's virtiofs share produce ownership mismatches. Named volumes behave the same on both hosts and keep the repository out of sandboxes.

**Effect on the handoff:** the `/opt/dsh/workspaces/*` layout from handoff §4.2 is replaced by volumes. `/opt/dsh` on Ubuntu keeps only the checkout, credentials and backups (change 5).

**Alternative:** bind mounts with `:U` relabelling. Rejected: Podman-only syntax, which breaks parity with Docker.

### D3. One sandbox base image, thin variants

`images/sandbox/Containerfile` builds from `python:3.12-slim` pinned by multi-arch index digest. It creates user 10001 and adds `tini`, `git`, `curl` and `ca-certificates`. The default command is `tini -- sleep infinity` until change 2.

A build arg selects extras:
- SB3: `build-essential`, Node LTS.
- SB4: Node LTS, reserved for change 4.

Images are built locally on each host from the same pinned base, so arm64 and amd64 come from the same index digest.

**Why Python:** change 2's runner is stdlib Python, so the base already carries its runtime.

**Alternative:** distroless. Rejected: SB3 needs a usable development shell.

### D4. Hardening via a YAML anchor

`x-sandbox: &sandbox` carries:
- `user: "10001:10001"`
- `read_only: true`
- `cap_drop: [ALL]`
- `security_opt: [no-new-privileges:true]`
- `pids_limit`
- `tmpfs: /tmp:size=512m,noexec,nosuid,nodev`
- `restart: unless-stopped`
- `logging: json-file` with `max-size`/`max-file`

Memory and CPU come from `${SBn_MEM}` and `${SBn_CPUS}`.

SB3 additionally mounts `home-development` at `/home/sandbox`. Package installation there is user-level only (`pip --user`, venvs, npm prefix). System packages need an image rebuild.

**Trade-off:** apt is unavailable at runtime. This is accepted because root inside a sandbox would defeat the hardening.

### D5. Egress: Squid dual-homed on sandbox networks plus `net-egress`

Sandbox networks are `internal: true`, so the proxy is the only exit. `proxy/squid.conf` defines:
- `acl sbN src 198.18.N.0/24`.
- `dstdomain` allowlists loaded from `proxy/allow-sb3.txt` and `proxy/allow-sb4.txt`.
- An inference rule: `dst ${INFERENCE_HOST}` plus `port 1234`.
- Before any allow: deny of private destinations, both as IP ranges and after DNS resolution (`dst` ACLs). The list is: loopback `127.0.0.0/8`, link-local `169.254.0.0/16`, RFC 1918 (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), CGNAT/VPN `100.64.0.0/10` (covers Tailscale), the container range `198.18.0.0/15`, and IPv6 loopback, link-local and ULA. This keeps sandboxes off the LAN, the VPN and each other.
- Access-log format with source IP, destination and status.

The proxy image is pinned by multi-arch digest and runs read-only with tmpfs for its spool and runtime directories.

Policy denial is distinguishable as an HTTP 403 from Squid. This lets tests check the policy without a live upstream (for example, SB1→inference expects "not 403").

**Alternatives considered:**
- nftables egress rules: host-specific, and not portable to the Podman VM.
- Per-sandbox networks with no proxy: gives no domain-level control.

### D6. Inference host name via environment

`INFERENCE_HOST` is set per host:
- macOS Podman: `host.containers.internal`, which gvproxy forwards to the Mac's loopback.
- Ubuntu Docker: `host.docker.internal`.

The proxy gets `extra_hosts: ["host.docker.internal:host-gateway"]`. LM Studio itself is not needed for this change's tests (see D5).

**Verified on macOS Podman 5.8.5 (rootful machine):** the machine leaves the host-internal IP empty, so `host-gateway` fails and `host.containers.internal` is not written to `/etc/hosts`. Containers use public DNS, so gvproxy's names do not resolve either. `scripts/podman-machine-setup.sh` is a one-time machine prerequisite: it sets `host_containers_internal_ip` in the VM's `containers.conf.d`, deriving the address (gvproxy's host forwarder, `.254` of the VM gateway subnet) from the VM route. After that, `host-gateway`, `host.containers.internal` and `host.docker.internal` all reach the Mac, and `compose.yaml` stays host-agnostic.

**Host isolation (verified gap):** internal networks still give the VM (or Docker host) an address on each bridge. Services bound to `0.0.0.0` on the host, such as sshd, were reachable from sandboxes at `198.18.N.1`; published container ports and external DNS were not. On macOS the setup script therefore also installs a persistent VM nftables table, `inet dsh_sandbox` (systemd unit `dsh-sandbox-nft.service`), which drops input from `198.18.1.0`–`198.18.4.255` except DNS (aardvark-dns on the bridge address). The Ubuntu host needs the equivalent host rule (change 5 design D2).

### D7. Per-host environment files

`env/macos-podman.env.example` sets small limits (e.g. 1–2 GB per sandbox, so the total fits an 8–12 GB Podman machine). `env/ubuntu.env.example` sets the handoff §8 values. Both examples are committed. The operator copies the one for the current host to `env/<host>.env`, which is gitignored by the parent repo's `*.env` rule; this follows the repository convention and allows local values such as ports and model names.

Invocation: `$COMPOSE --env-file env/<host>.env up -d`, with `COMPOSE` set to `podman compose` or `docker compose`. Podman Desktop must use the Docker Compose v2 provider (not `podman-compose`) so Compose semantics match Ubuntu.

### D8. Acceptance suite

`tests/` contains a pytest suite:
- `conftest.py` reads `COMPOSE` and `ENV_FILE`.
- Helpers run `$COMPOSE exec -T <svc> ...`.
- Test modules: `tests/foundation/test_environments.py` and `test_egress.py`.

The suite asserts outcomes from inside containers (permission errors, 403 vs non-403, file presence after `down`/`up`). Persistence tests use `down` without `-v`.

**Dependency:** pytest only, listed in `tests/requirements.txt`, installed into a local venv.

### D9. Parent-repo publication policy

This service lives in the public `Infrastructure` repo, whose gitleaks `private-ipv4` rule rejects RFC 1918 literals in committed files.

- Container networks use the RFC 2544 benchmark range `198.18.0.0/15`. It is never routed publicly, cannot collide with LAN or VPN routes, and is not matched by the rule.
- `.gitleaks.toml` gets one regex allowlist on `private-ipv4` for exactly the three standard CIDR strings (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`). The Squid deny list and these docs can name the ranges; any real host address is still caught.
- Real LAN or VPN ranges (needed later for host firewall rules) are kept only in gitignored local env files.

**Alternative:** a path allowlist for the whole service. Rejected: it would let real LAN addresses through.

## Risks / Trade-offs

- [Containers share the host kernel] → This is a practical boundary, not a microVM (handoff §11). Hardening reduces the attack surface; it is documented in the README.
- [Squid filters only HTTP/HTTPS; git-over-SSH and raw TCP are impossible] → This is intended. SB3 uses HTTPS remotes, documented.
- [DNS-based allowlists can be bypassed by domain fronting on shared CDNs] → Accepted for now. Allowlists stay narrow.
- [Podman `host-gateway` or `host.containers.internal` behaviour differs by version] → A task verifies resolution on the installed Podman and records the version in the README.
- [Rootless Podman on macOS does not enforce some limits identically (cgroup delegation in the VM)] → Tests assert limits from `inspect` and through a fork-bomb probe. If a probe is unsupported on macOS, the test is marked host-specific and must pass on Ubuntu in change 5.
- [arm64 vs amd64 package differences in SB3 toolchains] → The same base digest is used on both; differences surface in change 5's Ubuntu run.

## Migration Plan

Greenfield: nothing to migrate.

Rollback: `$COMPOSE down`. Volumes are retained unless `-v` is passed explicitly, and the README warns about `-v`.
