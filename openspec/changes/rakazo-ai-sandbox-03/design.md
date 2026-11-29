# Design

## Context

See `proposal.md - Why`. The repository already provides the layers this change needs:

- `terraform/homelab/stacks/ai-sandbox-02` shows the cloud-init Stack shape: one `module "guest"` on `modules/vm-cloudinit`, explicit `cores`, `memory` and `disk_size`, identity in a gitignored `terraform.tfvars`. `modules/profiles` defines `medium` as 2 cores, 4096 MB, 32 GB.
- `ansible/inventory/generate.py` maps Stack names to groups through `ROLE_GROUPS`. All `ai_sandbox` hosts are Live VMs for the guard in `site.yml`, so a real run needs `-e live_apply=true`.
- `site.yml` scopes roles on the shared `ai_sandbox` group by hostname: `dsh_stack` runs on `ai_sandbox_01`, `docker` and `hermes_agent` run on `ai_sandbox_02`.
- The `baseline` role enables `ufw` with default deny incoming, key-only SSH, `baseline_ufw_rules` and `baseline_ssh_from`. It cannot match on network interface.
- The `docker` role installs Docker Engine and Compose. Nothing in the repository installs Tailscale today. Guests joined the tailnet by hand, and `docs/guides/Guide-Model-Gateway-and-Tailscale.md` documents the commands only.
- Private inputs live in gitignored `terraform.tfvars`, `inventory/connection.yml`, `group_vars/all/private.yml` and `host_vars`. Committed files carry `.example` placeholders.

Upstream Rakazo facts, read from its documentation and `infra/compose` files:

- The published images Compose file (`docker-compose.images.yml`) publishes web on `${RAKAZO_WEB_BIND:-127.0.0.1}:${RAKAZO_WEB_PORT:-5173}:5173`. It passes `RAKAZO_ALLOWED_HOSTS` to the web service and `RAKAZO_EXTRA_AUTH_ORIGINS` to the API. It takes the tag from `RAKAZO_IMAGE_TAG`.
- Sign-in and API calls are accepted only from `WEB_ORIGIN`, `API_URL`, `BETTER_AUTH_URL` and the mobile app. A second address (a tailnet name or a LAN IP) needs `RAKAZO_EXTRA_AUTH_ORIGINS`. `https://` is accepted for any host. `http://` is accepted for loopback, `.local`, RFC 1918 addresses and `100.64.0.0/10`. `WEB_ORIGIN` stays the address for links, passkeys and OAuth callbacks.
- A host that is not reached as `127.0.0.1` also needs `RAKAZO_ALLOWED_HOSTS`. Without it the computer screen stays blank.
- Upstream says to put TLS in front of port 5173 for any real host. `SIGNUPS_ENABLED` and `SIGNUP_ALLOWLIST` control registration.
- The installer `install-images.sh` creates `.env` with random secrets and installs a host egress ruleset (`restrict-computer-egress.sh`). Bot computers default to restricted egress. An empty `SANDBOX_SUPERVISOR_TOKEN` fails startup closed.
- Upstream recommends 2 vCPUs and 4 GB of RAM for a server and needs Docker Engine 26 or newer.

## Goals / Non-Goals

**Goals:**
- One new guest whose whole stack (VM, Tailscale, Compose project) is reproducible from this repository and gitignored inputs. A second run changes nothing.
- Rakazo reachable from the LAN and from the tailnet, and from no other network path.
- The owner can test it, validate it and control it: sign in, create a bot, watch its computer, and stop or upgrade the stack from the controller.
- The interaction of `ufw`, Docker published ports and the Rakazo egress ruleset is decided and checked, not found later.

**Non-Goals:**
- Public exposure, Tailscale Funnel, Cloudflare or Traefik registration.
- Local model serving and the Anthropic Messages bridge.
- Backups of the Rakazo data.
- Any change to `rakazo-agent-vm`, to `compose_services`, or to the Terraform module interfaces.

## Decisions

**1. A new guest `ai-sandbox-03`, not an existing `ai_sandbox` host.**
Rakazo's supervisor holds the Docker socket and runs agent code in sibling containers. That is root-equivalent on the guest. `ai-sandbox-01` runs DSH, `ai-sandbox-02` runs Hermes, and `aisandbox01` carries other state. A new guest keeps the blast radius to one disposable VM. Alternative: add Rakazo to `ai-sandbox-02`. Rejected: Hermes keeps persistent credentials there, and a Rakazo bug or bot escape would reach them.

**2. The `medium` Profile, not `small`.**
The stack runs API, worker, web, Postgres, the supervisor and one browser-capable bot computer per bot. Upstream names 2 vCPUs and 4 GB as the server size. `small` is 1 core and 2048 MB, which cannot hold Postgres plus a browser. Alternative: `small` with a swap file. Rejected: the owner would debug memory pressure instead of testing Rakazo. The owner asked for a "small" guest, and `medium` is the smallest Profile that meets the upstream minimum. The Stack declares the Profile name so a later change to `small` is one line.

**3. Reuse the `ai-sandbox-02` Stack shape and the `ai_sandbox` group.**
The Stack is `ai-sandbox-03` with `ROLE_GROUPS["ai-sandbox-03"] = "ai_sandbox"`. The guest is a Live VM for the guard, which matches `ai_sandbox_02`. Alternative: a separate `rakazo` group outside the Live VM guard. Rejected: it breaks the naming the owner already uses for sandboxes, and the guard is cheap (`-e live_apply=true`).

**4. A dedicated `rakazo` role, not `compose_services`.**
Rakazo needs a project `.env` with six secrets, an optional egress ruleset, an engine-version assertion and a data-reset guard. The generic `compose_services` role has no hooks for these. The role renders a copy of upstream `docker-compose.images.yml` at a pinned upstream ref, so the Compose body does not drift on each upgrade. Alternative: run `install-images.sh` from Ansible. Rejected: it generates secrets itself and asks for `sudo` interactively. This repository must own the secrets so a rebuild does not rotate `ENCRYPTION_KEY`.

**5. Secrets are generated once by the owner into `private.yml`.**
`ENCRYPTION_KEY` must stay stable, or stored model credentials cannot be decrypted. The six values live in `group_vars/all/private.yml` and render into a mode-0600 project `.env`. A guard stops the role on an empty value or a `replace-me` placeholder. The `.example` file shows the command to generate each value (`openssl rand -hex 32`). Alternative: the standalone Compose file with its one-shot `secrets` volume. Rejected: the secrets then exist only in a Docker volume that this repository cannot rebuild or review.

**6. Listener scope: bind the LAN address, not `0.0.0.0` and not loopback.**
Docker publishes ports through its own iptables chains, ahead of `ufw`. A `0.0.0.0` bind would therefore ignore every `ufw` rule. The role sets `RAKAZO_WEB_BIND` to the guest's LAN address, so only the LAN interface listens. The `ufw` rule for 5173 from the LAN CIDR is still added as a second layer. Alternative: bind loopback and add a LAN reverse proxy. Rejected: it adds a Caddy layer and a certificate story for a test guest. Alternative: bind `0.0.0.0` and rely on `ufw`. Rejected for the bypass reason above.

**7. Tailscale from the vendor apt repository, with `tailscale serve` for HTTPS.**
The new `tailscale` role adds the vendor repository, installs the package, runs `tailscale up --authkey ... --hostname ...` only when `tailscale status --json` does not report `Running`, and sets `tailscale serve --bg --https=443 http://<lan-ip>:5173`. The serve target is the LAN address because decision 6 does not listen on loopback. `tailscale serve` gives a real certificate for `<host>.<tailnet>.ts.net`, and it is tailnet-only. Alternative: reach `http://<tailscale-ip>:5173` directly. Rejected: it needs a second bind address and gives plain HTTP for the origin that carries sign-in cookies. Alternative: Tailscale Funnel. Rejected: it is a public path (out of scope). Alternative: Tailscale subnet routing. Rejected: it changes the whole LAN's routes for one test service.

**8. The tailnet HTTPS name is canonical. The LAN address is an extra origin.**
`BETTER_AUTH_URL`, `WEB_ORIGIN`, `API_URL` and `RAKAZO_HOST` come from the tailnet name, because links, passkeys and OAuth callbacks need an HTTPS origin. `RAKAZO_EXTRA_AUTH_ORIGINS` holds `http://<lan-ip>:5173`, and `RAKAZO_ALLOWED_HOSTS` holds the LAN address and the tailnet name. Upstream accepts `http://` extra origins for private addresses. The LAN origin is plain HTTP on a trusted network, which is acceptable for a test guest. Alternative: LAN canonical and tailnet extra. Kept as the fallback: if verification task 6.4 shows that sign-in cookies do not persist over the HTTP LAN origin, swap the two and record the swap in the runbook.

**9. Host firewall: allow 5173 and SSH from the LAN, rely on Tailscale's own rules for the tailnet.**
`baseline_ufw_rules` for this host allows 5173 from the LAN CIDR (a placeholder in committed files). `baseline` cannot match on interface, so it cannot add a `tailscale0` rule. In kernel mode Tailscale inserts its own `ts-input` chain that accepts `tailscale0` traffic ahead of `ufw`. The design does not assume this: verification task 6.2 proves SSH and HTTPS work over the tailnet with `ufw` enabled, and the fix if they do not is a `before.rules` entry managed by the `tailscale` role. Alternative: extend `baseline` with interface rules now. Rejected: it changes a shared role for a case that may not exist.

**10. Restricted bot egress stays on, installed after Docker and before the first bot.**
Order in `site.yml`: Baseline, Docker, Tailscale, Rakazo. Inside the role: engine assertion, secrets guard, egress ruleset, Compose project. The ruleset comes from the upstream `restrict-computer-egress.sh` at the same pinned ref as the Compose file. A read-only check confirms the rules, and the role re-applies them if a reload flushed them. Bots reach the public internet and cannot reach the LAN, the Docker host or metadata addresses. Alternative: open egress so bots can reach LAN services. Rejected as default: the owner can opt in with a variable, and the role then records that the ruleset is removed.

**11. Registration is one switch, off by default, with no allowlist.** (Amended after deployment: the owner turned open registration on for ai-sandbox-03.) (Amended after deployment: an allowlist needs email delivery, and sign-up failed with "Registration requires email delivery".)
`SIGNUPS_ENABLED=true` and `SIGNUP_ALLOWLIST` from a gitignored variable until the owner account exists. The runbook then sets `SIGNUPS_ENABLED=false` and re-runs the role. Alternative: leave sign-up open on the LAN. Rejected: any LAN device could create an account that drives a shell and a browser.

**12. Model provider is configured in the Rakazo interface.**
The owner connects a provider during onboarding, and Rakazo stores the key encrypted with `ENCRYPTION_KEY`. The role does not template a provider key. Alternative: pass `OPENROUTER_API_KEY` in `.env`. Rejected for now: it gives every account a shared key, and a second secret in `private.yml` is not needed to test Rakazo.

**13. Verification is the definition of done.**
Build on the new guest (nothing to lose). Apply the Stack, run the playbook twice (the second run must report zero changes), then check: Terraform plan is additive; listeners match decision 6; sign-in works over both origins; SSH works over the tailnet; a bot computer starts restricted and cannot reach the LAN; reboot restores everything; an upgrade keeps data.

## Risks / Trade-offs

- **[Docker bypasses `ufw` for published ports]** → Bind a specific LAN address, never `0.0.0.0`. Task 6.1 lists sockets and scans from a second host.
- **[Supervisor holds the Docker socket and bots run agent code]** → A dedicated disposable guest, restricted bot egress, sign-up allowlist, no public path. A bot escape owns this guest only. Do not put production data or credentials on it.
- **[Plain HTTP on the LAN origin]** → Sign-in traffic is readable by any LAN host that can sniff the segment. Accepted for a test guest. Use the tailnet HTTPS origin for anything sensitive. Never reuse a real password.
- **[Cookies do not persist over the HTTP LAN origin]** → Confirmed after deployment: the session cookie is `Secure`, so a browser drops it on plain HTTP and the interface hangs after sign-in. Use the tailnet HTTPS address from the LAN too. The decision 8 fallback does not help, because the LAN has no HTTPS.
- **[Tailnet HTTPS needs an admin console setting]** → The role fails with a message that names the setting. The owner enables MagicDNS and HTTPS certificates once.
- **[`ENCRYPTION_KEY` loss makes stored credentials unreadable]** → The key lives in `private.yml`, which the owner backs up with the other private inputs. The role never regenerates it.
- **[Auth key reuse or leak]** → Use a single-use auth key. The role does not read it once the guest is joined. The key is `no_log` in tasks.
- **[Upstream Compose or egress script changes]** → Pin an upstream ref in a variable. An upgrade is a deliberate task: re-render, diff, then apply.
- **[`medium` is larger than the "small" the owner asked for]** → The reason is upstream's documented minimum. Changing the Profile is one line.
- **[Both `rakazo-agent-vm` and this change exist]** → Capability names differ, so archive does not collide. Both write to `docs/` and `site.yml`; the later change rebases on the earlier one.

## Migration Plan

1. Confirm the prerequisites: `vm-cloudinit`, a Golden image template on the chosen node, a working `generate.py`, the `docker` role, a Tailscale auth key and tailnet HTTPS enabled.
2. Create `terraform/homelab/stacks/ai-sandbox-03/` from `ai-sandbox-02`. Fill the gitignored `terraform.tfvars`.
3. Run `terraform init -backend=false`, `terraform validate` and `terraform plan`. Expect exactly one guest to add.
4. Apply. Confirm cloud-init, the static address and key-only SSH.
5. Add `ai-sandbox-03` to `ROLE_GROUPS`, add `host_vars/ai_sandbox_03.yml`, add the plays to `site.yml`, and regenerate `hosts.yml`.
6. Run `site.yml --limit ai_sandbox_03 -e live_apply=true --diff` twice. The second run reports zero changes.
7. Register the owner account, then switch sign-up off and re-run.
8. Rollback: archive the Rakazo volumes and the project directory, remove the guest from the tailnet in the admin console, then destroy only the `ai-sandbox-03` Stack. No other Role is touched.

## Open Questions

- Which Proxmox node hosts the guest, and what are its VM ID, MAC, address and tailnet name? These are private inputs, not design decisions.
- Which upstream ref (release tag) is pinned for the Compose file and the egress script? Task 5.1 picks the latest stable release at apply time.
