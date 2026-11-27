# Proposal

## Why

The Homelab has no guest that runs an AI agent stack you own end to end: a self-hosted Rakazo deployment, local models served headlessly by LM Studio's `llmster` daemon, and agents driven through Anthropic's Claude Agent SDK. Every such experiment today would have to be improvised on a Live VM that also carries production services. A dedicated guest, declared in Terraform and configured by Ansible like every other Role, makes the whole stack rebuildable from this repository, and reaches the operator only through Cloudflare Tunnels so nothing is listening on a public port.

## What Changes

- Add one new Standard VM Role (working name `agent-workbench`) with its own Terraform Stack under `terraform/homelab/stacks/`, cloned from that node's Golden image template (`vm-cloudinit` shape) and sized explicitly for local model serving rather than by an existing Profile.
- Add an Ansible Installation layer for the Role: a headless `llmster` (LM Studio CLI daemon) running as a service under the admin user, with model download/load pinned to declared variables, its OpenAI-compatible server bound to loopback only, and stated CPU/memory ceilings.
- Deploy Rakazo on that guest from published images (`ghcr.io/elie222/rakazo/app` plus Postgres and the sandbox supervisor) as a Compose project managed by Ansible, with every required secret generated once and kept in gitignored variables, web bound to loopback `127.0.0.1:5173`, and the public origin variables set from the tunnel hostname.
- Add Cloudflare Tunnel access: `cloudflared` installed as a service, one **named** tunnel per published endpoint (Rakazo web, and optionally the model API), hostnames supplied from gitignored variables, and Cloudflare Access protection required — no unauthenticated public exposure of an agent that can run a shell and a browser.
- Wire the two model paths the operator asked for: Rakazo bots pointed at `llmster`'s local OpenAI-compatible endpoint, and Claude Agent SDK clients pointed at a single declared base URL (`ANTHROPIC_BASE_URL`) — Anthropic's API by default, an Anthropic-Messages bridge only when a bot is meant to use a local model.
- Add the Role to the generated Ansible inventory, the `docs/proxmox-inventory.md` Role table, and a runbook section covering create → configure → tunnel → verify, including what stays manual (tunnel DNS, Access policy, model choice).

No **BREAKING** changes: no Live VM is touched, no existing Role's services change, and nothing new listens on a public interface. The guest is additive; removal is `terraform destroy` of its own Stack plus the Compose volumes it owns.

## Capabilities

### New Capabilities
- `homelab/agent-workbench`: the dedicated agent guest as a first-class Role — one Stack, cloud-init shape, explicit sizing, inventory membership, and what must be true after Terraform alone versus after Ansible.
- `homelab/local-model-serving`: headless LM Studio (`llmster`) as a managed service on that guest — install, model selection, loopback-only server, resource ceilings, lifecycle, and how consumers (Rakazo bots, Claude Agent SDK clients) reach the endpoint.
- `homelab/rakazo-self-host`: self-hosted Rakazo as a Compose project this repository owns — published images, required secrets, loopback binding, public origin settings, bot computer egress rules, upgrade and data-retention posture.
- `homelab/tunnel-access`: Cloudflare Tunnel access for guests with no inbound port — named tunnels as services, hostnames from gitignored variables, Access protection required, and the checks that prove a tunnel works and a direct connection does not.

### Modified Capabilities
<!-- None: `openspec/specs/` is still empty. The in-flight change `homelab-terraform-rebuild` defines homelab/vm-modules, homelab/vm-configuration and related deltas; this change reuses those layers without changing their requirements, and assumes that change lands first (see Out of scope). -->

## Impact

- New files: `terraform/homelab/stacks/agent-workbench/`, Ansible roles for llmster / Rakazo Compose / cloudflared under `ansible/roles/`, a playbook entry in `ansible/playbooks/site.yml`, inventory generator and group_vars entries, one runbook page under `docs/`.
- New runtime dependencies on the guest: Docker Engine and Compose (already provided by the existing `docker` role), `llmster` from LM Studio's installer, `cloudflared` package, iptables rules for Rakazo's restricted computer egress — which must be reconciled with the Baseline role's `ufw` host firewall.
- New secrets and inputs, all gitignored with committed `.example` versions: Rakazo Postgres and app passwords, `BETTER_AUTH_SECRET`, `ENCRYPTION_KEY`, `SCREEN_PROXY_SECRET`, `SANDBOX_SUPERVISOR_TOKEN`, Anthropic API key (or subscription path), tunnel hostnames, Cloudflare zone and Access tokens.
- New external dependency on Cloudflare: a DNS zone the operator controls, plus an Access application whose policy is created manually in the dashboard.
- Docs to update: `docs/proxmox-inventory.md` Role table, `docs/ansible.md` Role-to-playbook map, `docs/service-catalog.md`, and the recovery ordering doc (this guest depends on Golden image + its node only).

## Out of scope

1. GPU passthrough into the QEMU guest for model inference; CPU-only serving is the default and GPU acceleration stays a later experiment.
2. Any change to Live VMs, the network path, or existing Roles' services (owned by `homelab-terraform-rebuild`).
3. Rakazo source-checkout development builds, mobile/desktop client packaging, and hosted Rakazo Cloud.
4. Model fine-tuning, model zoo policy, or a shared model cache across guests.
5. Exposing any endpoint through the LAN reverse proxy or DNS Roles; this guest is reached only by Tunnel.
