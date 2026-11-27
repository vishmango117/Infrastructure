# Design

## Context

The repository already has the two layers this guest needs, both defined by the in-flight change `homelab-terraform-rebuild`: reusable shapes in `terraform/homelab/modules/` (`vm-cloudinit` clones from a per-node Golden image template and injects admin user, static address and gateway from gitignored variables) and an Ansible layer with a Baseline role (`community.general.ufw`, fail2ban, key-only SSH), a `docker` role, and a `compose_services` role that renders `templates/projects/<name>.yml.j2` plus a mode-0600 `.env` from `group_vars/all/private.yml`. Stacks are one per Role with local gitignored state; the inventory is generated from Stack state by `ansible/inventory/generate.py`; real values never appear in committed files.

Facts about the two upstream stacks, read from their own documentation:

- **Rakazo** self-hosts without a source checkout using published multi-arch images (`ghcr.io/elie222/rakazo/app`, `.../computer`, Postgres): an installer fetches `docker-compose.images.yml` and `.env.images.example`, generates secrets, and starts API + Graphile worker + Postgres + a sandbox supervisor that owns bot-container lifecycle. It requires Docker Engine 26+ (Compose v2 API 1.45 for bot-home volume subpaths), binds web to `127.0.0.1:5173`, expects TLS terminated in front of it, and needs `BETTER_AUTH_URL`, `WEB_ORIGIN`, `API_URL` and `RAKAZO_HOST` set to the public HTTPS origin. An empty `SANDBOX_SUPERVISOR_TOKEN` fails startup closed. Restricted bot-computer egress is a **host-level iptables ruleset** (`DOCKER-USER` chain plus an on-boot oneshot) that the supervisor verifies before starting any computer; without it, computers either fail to start or run with open egress. It supports local OpenAI-compatible servers (LM Studio, Ollama) natively, per bot.
- **llmster** is LM Studio's headless daemon for Linux hosts without a GUI: installed from the vendor installer script, driven by the `lms` CLI (`get`, `load --yes`, `server start --port`, `daemon up/down`), normally kept running by a systemd unit; models live under the user's `~/.lmstudio`; GPU offload is opt-in via `--gpu`.
- **Claude Agent SDK** speaks the Anthropic Messages API and honours `ANTHROPIC_BASE_URL` plus an API key/auth token. Pointing it at a non-Anthropic server means serving that wire format; LM Studio's server is OpenAI-compatible only, so local models through the Agent SDK need a translating gateway (LiteLLM-style) rather than the raw model endpoint.
- The repo already uses Cloudflare for DNS-challenge certificates on `gameservices` (`CLOUDFLARE_API_EMAIL`, `CLOUDFLARE_DNS_API_TOKEN` in gitignored vars), so an operator-controlled zone exists; nothing in the repository runs `cloudflared` today, and every existing public service is reached through Traefik plus a static address.

See proposal.md for motivation.

## Goals / Non-Goals

**Goals:**
- One new guest whose whole stack (VM → daemon → Compose project → tunnel) is reproducible from this repository plus gitignored inputs, with the same idempotency discipline as existing Roles (second run changes nothing).
- Public reachability only through named Cloudflare Tunnels behind Access; no inbound firewall hole, no published port beyond loopback, no LAN reverse-proxy registration.
- Model access is explicit: Rakazo → local OpenAI-compatible endpoint; Agent SDK → one declared base URL and credential.
- The interaction between the Baseline host firewall (`ufw`) and Rakazo's iptables egress ruleset is decided and verified, not discovered in production.

**Non-Goals:**
- Serving models for other Roles or a shared model cache; GPU passthrough into the guest (proposal defers it).
- Any LAN/DNS path for this guest, any change to Live VMs, and any Rakazo source-checkout development workflow.
- Backup coverage for the guest's Postgres volume and bot homes (owned by the storage/backups work), and monitoring/alerting integration beyond a health check.

## Decisions

**1. A new Role (`agent-workbench`) rather than reusing `dev-sandbox` or `coreservices`.**
Rakazo needs a Docker socket for its supervisor, a large model cache, and public exposure; the Live VMs carry production data, run personal user accounts (Baseline has never been applied to them for real), and already mount `/var/run/docker.sock` into Traefik. Alternative considered: reuse `dev-sandbox`. Rejected — it is an imported Live VM whose baseline hardening is deferred, and mixing an internet-facing agent with existing work on that guest makes every later experiment destructive.

**2. `vm-cloudinit` shape with explicit sizing overrides, not a new Profile.**
The documented rule for the estate is: new guest + template on node → cloud-init; a guest that differs from every Profile passes `cores`, `memory`, `disk_size` explicitly. Model serving needs far more RAM and disk than `memory-heavy` (12 GB / 128 GB) provides, so the Stack overrides rather than inventing a fifth Profile for one guest. Alternative: add a `model-serving` Profile to `modules/profiles`. Deferred — a Profile is justified when a second model guest appears; today it would be a single-use alias.

**3. Rakazo from published images, with its upstream Compose file as the project template.**
The `compose_services` role keeps owning the directory layout (`/srv/services/<project>/compose.yml`, mode-0600 `.env`) and idempotency via `docker_compose_v2`, but the compose body is a rendered copy of upstream `docker-compose.images.yml` (image tag from a variable, default never `latest`), not a hand-written project like `routing.yml.j2`. Alternative: hand-write the project. Rejected — upstream pins internal networks, the supervisor token contract, bot-home volume subpaths and computer image names; a hand copy would drift silently on every upgrade. Alternative: run `install-images.sh` unattended from Ansible. Rejected — it generates `.env` itself (secrets then not owned by this repository) and asks for sudo interactively to install the egress ruleset.

**4. Secrets are generated once into gitignored variables, never regenerated.**
Rakazo's `ENCRYPTION_KEY` must stay stable or stored model credentials become undecryptable; so all six startup secrets live in `group_vars/all/private.yml` (committed `.example` shows placeholders), templated into the project `.env`. A guard fails if a value still equals its placeholder. Alternative: let the upstream installer randomise them. Rejected — reruns and rebuilds would silently rotate credentials.

**5. llmster as a systemd service under the admin user, not a container.**
Model files, JIT loading state and LM Link credentials live in `~/.lmstudio` on the guest's disk; a host-level daemon keeps them there and matches vendor guidance for Linux servers. Alternative: a third-party `llmster` container image (separates binaries from state, no systemd). Rejected today — it needs the NVIDIA container toolkit for any GPU use, moves the model cache into a volume that this repository does not yet back up, and adds an unofficial dependency to a guest whose whole point is control.

**6. cloudflared named tunnels are the public edge; no host-side TLS termination.**
A named tunnel terminates TLS at Cloudflare's edge and forwards to the loopback port, so the guest needs no certificate, no ACME challenge and no inbound rule. The four Rakazo origin variables are set from one declared hostname. Alternative: reuse the Traefik pattern used by `coreservices`/`gameservices`/`dns`. Rejected — Traefik with Cloudflare DNS-challenge certificates requires a published port plus public DNS pointing at the guest, which is exactly what this Role must not do. A local Caddy in front of the upstreams is kept as an optional layer only if several services must share one hostname or need path routing and request limits; it never terminates public TLS.

**7. Access protection is mandatory, per endpoint.**
Each tunnel gets its own hostname and sits behind a Cloudflare Access application: browser-challenge policy for interactive Rakazo use, service-token credential for scripted/API access (including the model API when it is exposed at all). The credential material is operator-created and stored gitignored; configuration refuses to start a tunnel whose credential or DNS route is missing. Alternative: unauthenticated quick tunnels. Rejected — an agent that can drive a browser, a shell and bot containers must not be reachable by whoever finds the URL (spec `homelab/tunnel-access`).

**8. Two model paths, with the Anthropic bridge opt-in.**
Rakazo bots are configured against llmster's OpenAI-compatible endpoint directly (native support). Agent SDK clients default to `ANTHROPIC_BASE_URL=https://api.anthropic.com` with the operator's key; a LiteLLM-style gateway that republishes `/v1/messages` onto local models is behind an explicit variable, off by default. Alternative: always run the gateway and route everything through it. Rejected — one extra always-on proxy would become the single failure point for both paths and would need its own credentials audit; the spec instead requires configuration to state plainly when a bridge is required but absent.

**9. Egress ruleset applied after Docker, checked before every bot start.**
Order within the Role: Baseline (ufw, fail2ban) → `docker` → Rakazo egress ruleset (`DOCKER-USER` drops plus its on-boot oneshot) → Compose project. A read-only check confirms the rules are present; if they were flushed, configuration re-applies them rather than letting the supervisor fall back to open egress. Bot computers deliberately cannot reach LAN services; opening that requires an explicit variable and removal of the ruleset, recorded in `.env`. Alternative: leave egress open because the guest is isolated anyway. Rejected — restricted mode also blocks link-local metadata and host sockets, which matters for a guest whose whole purpose is running agent code.

**10. Verification mirrors the existing role-verification method.**
Build on a disposable clone from the Golden image (nothing to lose), run the playbook twice (second run must be a no-op), then check: model listing answers on loopback; another guest cannot reach it; tunnel hostname returns the Access challenge unauthenticated and the app when authorised; `iptables -S DOCKER-USER` still shows the drops after reboot. Alternative: test against a Live VM in check mode only. Rejected — this Role has no Live VM, and its interesting failures (firewall interaction, tunnel auth) need real runs.

## Risks / Trade-offs

- **Vendor installer is `curl | bash`.** → Pin an llmster version variable, run the installer once against a checksum-pinned download where possible, record the installed version in the verification output, and never re-run it blindly on reruns.
- **CPU-only inference may be too slow for agent loops.** → State expected throughput during verification; keep GPU offload as an explicit opt-in variable; if unacceptable, the fallback is running llmster on a host with GPUs and exposing only its tunnel — which changes no spec requirement (the endpoint stays loopback-bound and declared).
- **`ufw` and Docker's iptables chains can fight each other after reboot or firewall reload.** → Re-check `DOCKER-USER` in the verification step, rely on the ruleset's own on-boot unit, and keep Baseline's rule set unchanged (no new inbound allowances).
- **Upstream image churn (`edge` tag).** → Tag is a variable; upgrades are deliberate task steps with data preserved, and destructive volume resets require explicit confirmation.
- **Public exposure of an agent with shell/browser access.** → Access required by spec, per-endpoint hostnames, restricted bot egress, audit log on the guest; no path from this Role into the LAN network.
- **Disk growth from model cache.** → Sizing declared up front and configuration fails naming the variable when the selected model does not fit; model set is a declared list so accidental downloads are visible in `lms ls`.
- **Tunnel is a single point of access and Cloudflare is a hard dependency.** → Documented operator steps (tunnel credential, DNS route, Access policy) with actionable failure messages; local loopback checks remain available to the admin user.
- **This change depends on `homelab-terraform-rebuild` landing first** (modules, Golden image template, inventory generator). → Tasks state that dependency explicitly and start with a check for it rather than duplicating those layers.

## Migration Plan

1. Confirm the prerequisite layer exists: `vm-cloudinit` module, a Golden image template on the chosen node, and the inventory generator working.
2. Create the Stack from `stacks/_template`, fill gitignored variables (VM ID, MAC, address, sizing), then `terraform init -backend=false`, `validate`, review `plan` for exactly one new guest; apply.
3. Regenerate the inventory; run Baseline plus `docker` on the new guest for real (new guests are the documented exception to check-mode-only) and confirm key-only SSH and an enabled host firewall.
4. Run the llmster role: install, pull declared models, start the service; verify loopback listing works and off-guest connection is refused.
5. Run the Rakazo role: egress ruleset first (verify `DOCKER-USER`), then render compose project + `.env`, bring the stack up, set origin variables to the declared hostname, create the first account manually, and confirm a second run changes nothing.
6. Operator creates the tunnel credential, DNS route and Access policy in Cloudflare; then run the cloudflared role and verify both directions (hostname answers with challenge/allow, direct connection refused).
7. Wire model access: point one Rakazo bot at the local endpoint, configure an Agent SDK client against the declared base URL, and record which path is in use.
8. Rollback: destroy this Stack's guest only; archive `.env`, model cache and Compose volumes outside the repository before destroying, so a rebuild can either restore or start clean deliberately.

## Open Questions

- Which Proxmox node hosts this guest, with its VM ID, MAC and static address (operator's private Masterlist decides; all are Stack inputs, not spec decisions).
- Whether bot computers will ever need LAN/internal-proxy reachability, which would flip the egress decision for this guest.
- Backup coverage for the guest's Postgres volume, bot homes and model cache: owned by the storage work, but the retention policy (keep or discard on rebuild) should be settled before a real deployment runs long-term.
