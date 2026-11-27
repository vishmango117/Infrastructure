# Proposal

## Why

The DSH multi-sandbox deployment (agent handoff, phases 1–2) needs four isolated, persistent execution environments before any manager, DSH integration or model routing can be built or tested. This change delivers that container foundation as one Compose stack that runs unchanged on Podman Desktop (macOS, arm64) for verification and on Docker Engine (Ubuntu, amd64) for deployment.

This is change 1 of 5:
`add-sandbox-foundation` → `add-sandbox-manager` → `add-dsh-sandbox-integration` → `add-claude-delegation` → `add-ubuntu-production-deployment`.

## What Changes

- Add a Compose stack defining four persistent sandbox containers: `SB1` general, `SB2` research, `SB3` development, `SB4` claude.
- Apply the baseline hardening to every sandbox: non-root user, `no-new-privileges`, all capabilities dropped, read-only root filesystem, noexec `/tmp` tmpfs, CPU/memory/PID limits, no Docker socket, no privileged mode, no host-sensitive mounts.
- Give each sandbox its own named workspace volume. SB3 also gets a persistent home volume for user-level toolchains and package caches.
- Put each sandbox on its own internal-only network, with no route to the other sandboxes or the internet.
- Add an egress proxy that applies a per-sandbox outbound policy: SB1 inference endpoint only, SB2 public internet, SB3 package-registry allowlist, SB4 Anthropic API allowlist. Private, LAN, VPN (CGNAT) and link-local destinations are denied by default.
- Add committed per-host environment examples (`env/macos-podman.env.example`, `env/ubuntu.env.example`) that set resource limits and the inference host name. The operator copies one to a gitignored `env/<host>.env`. The Compose file stays identical across hosts.
- Use the RFC 2544 range `198.18.0.0/15` for container networks, and add a narrow allowlist for the three standard private CIDR strings to the parent repo's `.gitleaks.toml`, so the service complies with the repo's no-private-IP publication rule.
- Add a pytest acceptance suite that runs against the live stack through `podman compose` or `docker compose`. It covers isolation, hardening, egress policy and persistence across restarts.
- Add the service README following the `Infrastructure/services` convention (purpose, deployment, ports, persistent data, access controls).

## Capabilities

### New Capabilities

- `sandbox-environments`: The four persistent sandbox containers. Covers their identities, workspace isolation, container hardening, resource limits and persistence across restarts.
- `sandbox-egress`: Network isolation between sandboxes, and the per-sandbox outbound access policy enforced through the egress proxy.

### Modified Capabilities

None. There are no existing specs.

## Impact

- New files in this repo: `compose.yaml`, `env/*.env`, `images/sandbox/Containerfile`, `proxy/`, `tests/`, `README.md`.
- Host prerequisites:
  - macOS: Podman Desktop with a Docker Compose v2 provider, and a Podman machine with enough memory for the macOS limits.
  - Ubuntu: Docker Engine with the Compose plugin. The Ubuntu rollout itself is change 5.
- No DSH, manager or credentials are introduced yet. Sandboxes run an idle init process until change 2 adds the in-sandbox runner.
