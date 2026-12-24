# Design

## Context

See `proposal.md - Why`. The repository already provides the layers this change needs:

- `terraform/homelab/stacks/_template` declares the `proxmox` provider and the gitignored `terraform.tfvars` shape; `modules/vm-cloudinit` clones a Golden image on the same node and injects the admin user, static IPv4 address, DNS and SSH keys from variables. `modules/profiles` defines `small`, `medium`, `large`, `memory-heavy`.
- `terraform/homelab/stacks/cs-test` and `k3s-main` show the existing cloud-init Stack pattern: one `module "guest"` or `module "nodes"`, explicit identity variables, and committed `.example` files only.
- `ansible/inventory/generate.py` builds `hosts.yml` from Terraform state and maps Stack directories to Ansible groups; `ansible/roles/docker` installs Docker Engine and Compose; `ansible/roles/baseline` applies SSH hardening, ufw and fail2ban; `ansible/roles/compose_services` owns the services root and Compose projects.
- Private inputs live in gitignored `terraform.tfvars`, `ansible/inventory/connection.yml` and `ansible/inventory/group_vars/all/private.yml`; committed files carry `.example` placeholders.

Hermes Agent facts from the upstream documentation:

- The official image is `nousresearch/hermes-agent`. Stable tags are `stable` / `latest`; versioned tags exist, and a digest is the exact deployment pin.
- The image keeps all state in `/opt/data` and can be upgraded by replacing the image without losing configuration.
- `gateway run` is supervised by s6-overlay; the container stays alive while the gateway and optional dashboard run.
- The dashboard runs on port 9119, can be enabled with `HERMES_DASHBOARD=1`, and uses `HERMES_DASHBOARD_BASIC_AUTH_USERNAME`, `HERMES_DASHBOARD_BASIC_AUTH_PASSWORD` and `HERMES_DASHBOARD_BASIC_AUTH_SECRET` for the bundled username/password provider. A non-loopback bind fails closed unless an auth provider is configured.
- The OpenAI-compatible API server is off unless `API_SERVER_ENABLED=true`; exposing it off loopback requires `API_SERVER_KEY`.
- Hermes requires a model with at least 64,000 tokens of context.
- `HERMES_UID` and `HERMES_GID` map the container user to the host user that owns `/opt/data`.

## Goals / Non-Goals

**Goals:**
- One new cloud-init Standard VM Role, additive and reproducible from Terraform plus gitignored inputs.
- One Docker Compose deployment of Hermes Agent with persistent state, an authenticated LAN dashboard, a declared model/provider, and an off-by-default API server.
- Idempotent configuration: a second Ansible run changes nothing, and an image upgrade does not destroy state.
- Clear verification that the Terraform plan is additive, the dashboard is authenticated, a chat turn works, and the new guest is not treated as a Live VM.

**Non-Goals:**
- Reusing `ai-sandbox`, `coreservices` or `dev-sandbox`; those are Live or carry other state.
- Public exposure through Cloudflare Tunnel, Traefik, DNS or a public port; the dashboard is LAN-only for this change.
- Messaging gateway platforms, local model inference, GPU serving, data migration from another agent installation, or automatic upgrades.
- Changing `compose_services` or the Terraform module interfaces. The deployment role is separate because Hermes needs `config.yaml` and uid-specific container mapping that the generic Compose role does not provide.

## Decisions

**1. A new `hermes_agent` Role, not an existing guest.**
The existing `ai-sandbox` is a Live legacy guest with other sandbox state; `coreservices` carries production media; `dev-sandbox` is a Live workstation. Hermes keeps persistent sessions, skills and credentials, so mixing them into any of those guests makes later rebuilds destructive and unreviewable. Alternative considered: reuse `ai-sandbox` because it is already an AI guest. Rejected: its imported `vm-legacy` shape, deferred Baseline and other stack state make it a poor agent host.

**2. Reuse `_template` and `vm-cloudinit`; no new Terraform module.**
The new Stack is a copy of the existing Stack shape with `module "guest"` using `vm-cloudinit` and explicit identity variables. Sizing is declared in the Stack (4 cores, 8192 MB, 32 GB) per the owner's decision for this guest: a gateway, dashboard and Docker exceed the `medium` Profile's 2 cores / 4096 MB. Alternative: add a new Profile. Rejected: a single-use Profile would add shared maintenance cost for one guest, and the module already accepts explicit `cores`, `memory` and `disk_size`.

**3. A dedicated Ansible role `hermes_agent`, reusing the `docker` role.**
The role assumes Docker Engine and Compose from the existing `docker` role. It creates `/srv/services/hermes/data`, renders `config.yaml` and `.env`, renders `compose.yml`, and runs `docker compose up -d`. Alternative: reuse `compose_services` for the Compose body. Rejected because that role writes a project `.env` for Compose interpolation, not Hermes' own `/opt/data/.env`, and it has no config-file task or uid mapping; adding project-specific logic to the shared role would blur its contract.

**4. Persistent host bind mount with matching uid/gid.**
Mount `/srv/services/hermes/data` to `/opt/data`. The role reads the admin user's uid and gid and passes them as `HERMES_UID` / `HERMES_GID`; the data directory is owned by `administrator`. This keeps sessions, skills, `config.yaml` and `.env` visible on the host for backup and inspection. Alternative: a named Docker volume. Rejected for this Role because host-visible state is easier to back up and review; named volumes would hide the state from the host and survive Terraform destroy unexpectedly.

**5. Configuration is declarative, not an interactive setup wizard.**
The role templates `config.yaml` with `model.provider`, `model.default`, `model.base_url` and `model.api_key: ${HERMES_MODEL_API_KEY}`. The `.env` contains `HERMES_MODEL_API_KEY`, dashboard credentials and optional API-server values. This avoids the interactive `hermes setup` path and makes reruns deterministic. Alternative: run `docker run ... setup` once. Rejected: it prompts for keys and is not reproducible from committed inputs.

**6. Dashboard is authenticated and LAN-only.**
Set `HERMES_DASHBOARD=1`, `HERMES_DASHBOARD_HOST=0.0.0.0` inside the container, `HERMES_DASHBOARD_PORT=9119`, and publish 9119 on the guest. Configure the basic auth provider with a username, password and restart secret. The host firewall allows 9119 from the LAN. Alternative: bind the dashboard to container loopback and reach it through an SSH tunnel. Rejected for this change because the Role is meant to be a managed LAN service and the operator explicitly wants a deployable agent; the tunnel/public path is out of scope. The auth provider is mandatory on a non-loopback bind.

**7. API server is off by default.**
No `API_SERVER_ENABLED`, no `API_SERVER_KEY` and no port are rendered by default. If an operator enables it, they must set `API_SERVER_ENABLED`, `API_SERVER_HOST=0.0.0.0`, an `API_SERVER_KEY` of at least 8 characters, and a firewall rule; the runbook documents that this is a deliberate exposure. Alternative: always enable the API server. Rejected: it adds an unauthenticated-by-default exposure risk and is not needed for the dashboard chat.

**8. Image tag is a variable; upgrades are deliberate.**
The compose template uses `{{ hermes_image_tag }}`, with `stable` as the placeholder default and a versioned tag/digest as the recommended production pin. A version change is an explicit task, and the data directory is backed up before an upgrade or reset. Alternative: `latest`. Rejected: `latest` silently changes the agent version on every deployment.

**9. The guest joins the `ai_sandbox` group under a hostname-scoped Role.**
The owner wants the Hermes host labelled `ai-sandbox-02` and grouped with the AI sandboxes, so `ROLE_GROUPS` maps `"ai-sandbox-02": "ai_sandbox"` and there is no `hermes_agent` group. Because the DSH stack shares that group, the DSH play is scoped to `inventory_hostname == 'ai_sandbox_01'`, Docker and the `hermes_agent` role are scoped to `ai_sandbox_02`, and the Hermes variables live in `host_vars/ai_sandbox_02.yml` (host vars beat the group's DSH firewall rule set). The guest is therefore a Live VM: a real run passes `-e live_apply=true`.

**10. Verification is the definition of done.**
Build on the new guest (nothing to lose), apply the Stack, run Baseline, Docker and the Hermes role, then verify: `terraform plan` is additive; `docker compose ps` shows the service; `curl /api/status` shows `auth_required: true` and `basic`; an unauthenticated dashboard request is refused; an authenticated chat turn returns a response; a reboot restores the container; a second role run changes nothing; no public port/tunnel exists.

## Risks / Trade-offs

- **Image tag and release churn.** → Pin a versioned tag or digest in private variables; upgrades are manual; verify the image digest before applying. `stable` is only the placeholder.
- **Agent code execution inside the container.** → The container has no Docker socket and only the data directory is mounted; dashboard access is authenticated and LAN-only. The agent can still execute commands inside the container and reach the network; this is the expected agent capability, not a host escape. Never expose the dashboard publicly in this change.
- **uid/gid mismatch.** → The role obtains the admin user's uid/gid at configuration time. If the admin account changes, re-render the compose file and restart.
- **Dashboard secret and password are secrets.** → They live in gitignored variables; the `.env` file is mode 0600. Missing values stop the role rather than starting an unauthenticated dashboard.
- **Provider/model choice affects success.** → The model must meet the 64K context minimum; an invalid model or missing key fails before a working chat is claimed.
- **State is not backed up by this change.** → The data directory is host-visible but backup coverage belongs to the storage/backups work. A rebuild needs an explicit backup and restore step.
- **LAN dashboard exposure.** → Any LAN client can reach the login page; authentication limits access but does not make the agent harmless. The dashboard is not a public surface and must not be tunnelled without a separate Access decision.

## Migration Plan

1. Confirm the prerequisite layer: `vm-cloudinit`, a Golden image template on the chosen node, working `inventory/generate.py`, and the existing `docker` role.
2. Create `terraform/homelab/stacks/ai-sandbox-02/` from `stacks/_template`; add `main.tf`, `variables.tf`, `providers.tf`, `versions.tf` and `terraform.tfvars.example`; fill the gitignored `terraform.tfvars`.
3. `terraform init -backend=false`, `terraform validate`, review `terraform plan`; expect exactly one guest to add and no changes to other Stacks.
4. Apply; confirm cloud-init, admin user, static address and key-only SSH.
5. Add the Stack to the inventory generator and `site.yml`, add `host_vars/ai_sandbox_02.yml`, and use the existing `ai_sandbox` connection entry; regenerate `hosts.yml`.
6. Run Baseline, Docker and the `hermes_agent` role; verify the dashboard auth gate and a working chat turn.
7. Re-run the role and expect no changes; reboot and confirm the service returns; audit ports and firewall.
8. Rollback: destroy only this Stack and archive `/srv/services/hermes/data` first; no other Role is touched.

## Open Questions

- Which Proxmox node hosts the guest, and its VM ID, MAC and static address? These are private Masterlist inputs, not design decisions.
- Which provider and model are used, and does the model meet the 64K context minimum? These are private variables.
- Is public access ever required later? If so, that is a separate tunnel/Access change, not part of this one.
- What backup/retention policy applies to `/srv/services/hermes/data`? Owned by the storage work.
