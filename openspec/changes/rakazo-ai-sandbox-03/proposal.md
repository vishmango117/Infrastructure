# Proposal

## Why

Rakazo is not deployed anywhere in the Homelab. The in-flight change `rakazo-agent-vm` plans a large public guest with local model serving and Cloudflare Tunnel. The owner now wants a smaller step: one new small guest, `ai-sandbox-03`, that runs Rakazo so the owner can test it, validate it and control it from the LAN and from Tailscale. This change delivers that step without public exposure and without waiting for the larger plan.

## What Changes

- Add a new Standard VM, `ai-sandbox-03`, with a Terraform Stack under `terraform/homelab/stacks/ai-sandbox-03/`. It joins the `ai_sandbox` group, next to `ai-sandbox-01` and `ai-sandbox-02`.
  - Copy the `ai-sandbox-02` Stack shape: one `module "guest"` on `modules/vm-cloudinit`, cloned from the Golden image on the target node.
  - Use the `medium` Profile (2 cores, 4096 MB, 32 GB). The `small` Profile (1 core, 2048 MB, 16 GB) is below the 2 vCPU / 4 GB that upstream Rakazo documents for a server.
  - Keep VM ID, MAC, static address, gateway, template ID and SSH keys in a gitignored `terraform.tfvars`.
- Add an Ansible role `rakazo` that deploys Rakazo from the published images as one Compose project.
  - Pinned image tag, all startup secrets from gitignored variables, web port published on the guest's LAN address only (never `0.0.0.0`).
  - Bot computers run as Docker containers with restricted egress.
  - Sign-up is limited to an allowlist while the guest is a test system.
- Add an Ansible role `tailscale` that installs Tailscale, joins the guest to the tailnet with a gitignored auth key, and publishes Rakazo over tailnet HTTPS with `tailscale serve`.
- Set the Rakazo origins so one canonical HTTPS tailnet origin and one LAN origin both sign in: `BETTER_AUTH_URL`, `WEB_ORIGIN`, `API_URL` and `RAKAZO_HOST` from the tailnet name, `RAKAZO_EXTRA_AUTH_ORIGINS` and `RAKAZO_ALLOWED_HOSTS` for the LAN address.
- Wire the guest into the inventory generator, `site.yml`, host variables and the firewall rules, and document it in `docs/`.

No **BREAKING** changes. No Live VM is changed. No existing Stack is rewritten.

## Capabilities

### New Capabilities
- `homelab/ai-sandbox-03-vm`: the new cloud-init Standard VM — additive Terraform, identity from gitignored inputs, inventory membership, hostname-scoped plays and scoped destruction.
- `homelab/rakazo-lan-tailnet-deployment`: Rakazo as a managed Compose project reachable from the LAN and the tailnet — pinned images, secrets, origins, listener scope, restricted bot egress, sign-up control and data retention.
- `homelab/tailscale-access`: Tailscale on a guest — package install, tailnet join from a gitignored auth key, tailnet HTTPS publishing, and the check that the host firewall does not cut it off.

### Modified Capabilities
None. `openspec/specs/` is still empty.

## Impact

- New files: `terraform/homelab/stacks/ai-sandbox-03/`, `ansible/roles/rakazo/`, `ansible/roles/tailscale/`, `ansible/inventory/host_vars/ai_sandbox_03.yml`, `docs/rakazo.md`, `docs/guides/Guide-Tailscale.md` (or an extension of `Guide-Model-Gateway-and-Tailscale.md`).
- Changed files: `ansible/inventory/generate.py` (`ROLE_GROUPS`), `ansible/playbooks/site.yml` (Docker, Tailscale and Rakazo plays scoped to `ai_sandbox_03`), `ansible/inventory/group_vars/all/private.example.yml`, `docs/ansible.md`, `docs/service-catalog.md`, `docs/proxmox-inventory.md`, `docs/recovery-runbook.md`, `docs/security.md`.
- New runtime dependencies on the guest: Docker Engine 26 or newer with Compose (existing `docker` role), the `tailscale` package, and the `iptables` ruleset that upstream Rakazo uses for restricted bot egress.
- New secrets, all gitignored with `.example` placeholders: `rakazo_postgres_password`, `rakazo_postgres_app_password`, `rakazo_better_auth_secret`, `rakazo_encryption_key`, `rakazo_screen_proxy_secret`, `rakazo_sandbox_supervisor_token`, `tailscale_auth_key`.
- Operator inputs outside this repository: MagicDNS and HTTPS certificates must be enabled in the tailnet admin console, and the owner supplies a Tailscale auth key.

## Out of scope

1. Public internet exposure, Cloudflare Tunnel, Cloudflare Access and Traefik registration. The larger change `rakazo-agent-vm` owns them.
2. Local model serving with `llmster` and the Anthropic Messages bridge. The owner connects a model provider inside the Rakazo web interface.
3. Reusing `ai-sandbox-01`, `ai-sandbox-02` or `aisandbox01`. They carry the DSH stack, Hermes and other state.
4. Backups of the Postgres volume, bot homes and the `secrets` material. The storage and backups work owns them. The runbook requires a manual archive before an upgrade or a reset.
5. Changing `rakazo-agent-vm`. Both changes may be applied. If the owner later builds the larger guest, that change reuses the secrets and egress decisions recorded here.
6. Rakazo source-checkout builds, desktop and mobile client packaging, and automatic upgrades.
