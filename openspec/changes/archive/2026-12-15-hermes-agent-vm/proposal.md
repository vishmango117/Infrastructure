# Proposal

## Why

The Homelab has no reproducible Role for an always-on agent. Hermes Agent (Nous Research) keeps persistent sessions, skills, memories and credentials in one data directory, so it needs a dedicated guest that can be rebuilt from Terraform and Ansible without mixing agent state into a Live VM that already carries production services. A new Standard VM Role, built from the existing Golden image and existing Docker layer, makes the deployment repeatable and reviewable.

## What Changes

- Add a new Standard VM, `ai-sandbox-02`, with a Terraform Stack under `terraform/homelab/stacks/ai-sandbox-02/`; it joins the `ai_sandbox` group and keeps the `hermes_agent` deployment role.
  - Copy the existing `stacks/_template` pattern and declare the guest through the existing `modules/vm-cloudinit`; no new Terraform module or provisioning script is added.
  - Clone from the Golden image template on the target node, use a declared Profile (`medium`) and keep VM ID, MAC, static address, gateway, template ID and SSH keys in a gitignored `terraform.tfvars`.
- Add an Ansible deployment role `hermes_agent` that reuses the existing `docker` role and deploys Hermes Agent as one Docker Compose service with a persistent host data directory.
  - Pinned image tag, `gateway run`, dashboard enabled with username/password authentication, and the dashboard published on the guest's LAN address.
  - Model/provider, image tag, dashboard credentials, API key and dashboard restart secret are declared in gitignored variables; committed files keep `.example` placeholders.
  - API server stays disabled by default; enabling it requires an explicit `API_SERVER_KEY` and a firewall rule.
- Wire the new Role into the generated inventory, `site.yml`, group variables, and public documentation (`docs/proxmox-inventory.md`, `docs/ansible.md`, `docs/service-catalog.md`, and a runbook section).
- Add verification that the new guest is additive, the dashboard is authenticated, the gateway serves a working turn, re-running the role changes nothing, and the Terraform plan does not modify any existing guest.

No **BREAKING** changes: no Live VM is replaced, no existing Role's services change, and no existing Terraform state is rewritten.

## Capabilities

### New Capabilities
- `homelab/hermes-agent-vm`: a dedicated cloud-init Standard VM Role for Hermes Agent — additive Terraform generation, declared identity from gitignored inputs, inventory membership, and scoped destruction.
- `homelab/hermes-agent-deployment`: the Hermes Agent runtime as a managed Compose service — pinned image, persistent data directory and secrets, declared model/provider, authenticated dashboard, optional API server, idempotent configuration, and verification.

### Modified Capabilities
None. `openspec/specs/` is still empty; this change reuses the layers described by the in-flight `homelab-terraform-rebuild` change without changing its requirements.

## Impact

- New files: `terraform/homelab/stacks/ai-sandbox-02/` (Stack, variables, `.tfvars.example`), `ansible/roles/hermes_agent/` (deployment role), `ansible/inventory/host_vars/ai_sandbox_02.yml`, `ansible/roles/.../templates/...`, and a new `docs/hermes-agent.md` runbook.
- Changes to existing files: `ansible/inventory/generate.py` maps `ai-sandbox-02` to `ai_sandbox`; `ansible/playbooks/site.yml` adds the Role to the Docker hosts and the Hermes deployment play; `ansible/inventory/connection.example.yml` and `group_vars/all/private.example.yml` add the new inputs; `docs/proxmox-inventory.md`, `docs/ansible.md` and `docs/service-catalog.md` get Role rows.
- New runtime dependency on the guest: Docker Engine and Compose from the existing `docker` role. Hermes Agent is the `nousresearch/hermes-agent` image; its state lives in `/srv/services/hermes/data`.
- New secrets, all gitignored: model provider API key, dashboard password, dashboard restart secret, optional API server key, and the Role's SSH key.
- Docs to update: inventory table, playbook map, service catalog, and recovery ordering. Backups for the Hermes data directory are owned by the storage/backups work.

## Out of scope

1. Reusing an existing guest (`ai-sandbox`, `coreservices`, `dev-sandbox`) instead of creating a dedicated VM. The existing guests are Live or carry other state, and mixing Hermes data into them would be destructive and hard to review.
2. Messaging gateway platforms (Telegram, Discord, Slack, etc.), Cloudflare Tunnel or public exposure, and any public internet path for the dashboard.
3. Local model serving or GPU inference; Hermes uses the declared provider endpoint.
4. Migrating data from any existing agent installation, and automatic Hermes upgrades.
5. Changing the Terraform module interfaces or the existing `compose_services` role. The deployment role is separate because Hermes needs its own config file and uid-specific container mapping.
