# Tasks

> Owner override after deployment: the Stack and guest are `ai-sandbox-02`, the guest is in the
> `ai_sandbox` group, the `hermes_agent` group was removed, and DSH stays hostname-scoped to
> `ai_sandbox_01`. Tasks 1.x-3.x describe the first wiring that was then renamed.

## 1. Prerequisites and inputs

- [x] 1.1 Confirm the prerequisite layers exist: `terraform/homelab/modules/vm-cloudinit`, a Golden image template on the intended node, `terraform/homelab/stacks/_template`, the `docker` role, and a working `ansible/inventory/generate.py`. Verify by reading the module variables, listing the template Stacks, and running the generator for an existing Role.
- [x] 1.2 Record the guest's private Terraform inputs in a gitignored `terraform.tfvars`: node name, VM ID, guest name, Golden image template VM ID, MAC address, static IPv4 address, gateway, DNS servers and SSH public keys. Verify `git status` shows only the `.example` and that the example contains placeholders only.
- [x] 1.3 Add the private Ansible inputs: provider, model, base URL, provider API key, image tag, dashboard username, dashboard password, dashboard restart secret, optional API server key, and the Role's SSH connection entry. Verify committed files contain placeholders and no real secret.

## 2. Terraform Stack

- [x] 2.1 Create `terraform/homelab/stacks/hermes-agent/` from `stacks/_template`: `variables.tf`, `providers.tf`, `versions.tf`, `main.tf` and `terraform.tfvars.example`. Use `modules/vm-cloudinit` with `profile = "medium"`, `node_name`, `vm_id`, `name`, `template_vm_id`, identity variables and SSH keys.
- [x] 2.2 Run `terraform init -backend=false` and `terraform validate` in the new Stack. Verify both succeed.
- [x] 2.3 Run `terraform plan` with the real `terraform.tfvars`. Verify it proposes exactly one cloud-init guest to add and no changes to any other Stack's guest.
- [x] 2.4 Apply the plan. Verify the guest boots, cloud-init creates `administrator`, the static address and guest agent report correctly, and SSH with the Role key works.
- [x] 2.5 Confirm the Stack's comments state the shape choice and the `medium` sizing rationale. Verify the documented example plan matches the actual plan.

## 3. Inventory and playbook wiring

- [x] 3.1 Add `"hermes-agent": "hermes_agent"` to `ROLE_GROUPS` in `ansible/inventory/generate.py` and exclude `hermes_agent` from `live_vms`. Verify the new guest is emitted under `standard_vms` but not under `live_vms`.
- [x] 3.2 Add `ansible/inventory/group_vars/hermes_agent.yml` with `baseline_ufw_rules` for the dashboard port and the Role's non-secret variables. Verify the file is committed with placeholders only and that it does not add a `compose_services_projects` entry.
- [x] 3.3 Add a `hermes_agent` entry to `ansible/inventory/connection.example.yml` and to the gitignored `connection.yml`; verify `ssh -i <role-key> administrator@<guest-ip> true` works after apply.
- [x] 3.4 Add `hermes_agent` to the Docker hosts list in `ansible/playbooks/site.yml` and add a Hermes deployment play after Docker. Verify the play order is Baseline → Docker → Hermes.
- [x] 3.5 Regenerate `ansible/inventory/hosts.yml` after the Stack is applied. Verify the `hermes_agent` group contains one host with the guest's address, node and VM ID, and that the host is not in `live_vms`.

## 4. Ansible deployment role

- [x] 4.1 Create `ansible/roles/hermes_agent/` with `defaults/main.yml`, `tasks/main.yml` and templates for `config.yaml`, `.env` and `compose.yml`. Verify the role runs after Docker and does not depend on `compose_services`.
- [x] 4.2 Create `/srv/services/hermes/data` owned by `administrator` with mode 0700; read the admin user's uid and gid from `getent passwd administrator`. Verify `stat` shows the owner and mode.
- [x] 4.3 Render `/srv/services/hermes/data/config.yaml` with `model.provider`, `model.default`, `model.base_url` and `model.api_key: ${HERMES_MODEL_API_KEY}`. Verify the YAML parses and no interactive setup is required.
- [x] 4.4 Render `/srv/services/hermes/data/.env` mode 0600 with `HERMES_MODEL_API_KEY`, dashboard credentials and optional API-server values. Verify a placeholder or missing key stops the role by name, and reruns keep existing values.
- [x] 4.5 Render `/srv/services/hermes/compose.yml` with `nousresearch/hermes-agent:{{ hermes_image_tag }}`, the data bind mount, `HERMES_UID` / `HERMES_GID`, `HERMES_DASHBOARD=1`, dashboard host/port, `gateway run`, and the 9119 publish. Verify `docker compose config` parses and no API port appears by default.
- [x] 4.6 Run `docker compose up -d` for the Hermes project. Verify `docker compose ps` shows the service running and `docker logs` shows the gateway.
- [x] 4.7 Verify dashboard auth: `curl -s http://<guest>:9119/api/status` reports `auth_required: true` and `basic`; an unauthenticated request returns the login/refusal page; an authenticated request loads the dashboard.
- [x] 4.8 Verify a working turn from the dashboard chat or `docker compose exec hermes` with a specific prompt; verify the response names the declared model and uses a tool if needed.
- [x] 4.9 Re-run the role and verify it reports no changed tasks; reboot the guest and verify the container returns. If uid/gid or admin ownership changed, re-render and restart.
- [x] 4.10 With the optional API-server variables, verify enabling requires a non-empty `API_SERVER_KEY`, the port is published deliberately, and requests without the key are refused.

## 5. Exposure and secret audit

- [x] 5.1 Audit the guest's listeners and firewall: only 9119 is published and allowed from the LAN; no 8642 API port and no tunnel/reverse-proxy registration exist by default. Verify from another node that no public path reaches the dashboard.
- [x] 5.2 Verify `/srv/services/hermes/data/.env` is mode 0600, owned by `administrator`, and the data directory is mode 0700. Verify no secret appears in committed files and `gitleaks` finds only placeholders.
- [x] 5.3 Verify the data directory is host-visible and backed up before any image upgrade or destructive reset; verify an upgrade keeps sessions, skills and config.

## 6. Documentation

- [x] 6.1 Add `docs/hermes-agent.md` with create → configure → verify → upgrade → rollback, the exact secret locations, the dashboard auth check, the API-server opt-in, and backup requirements.
- [x] 6.2 Add the `hermes_agent` row to `docs/proxmox-inventory.md`, the Role-to-playbook map in `docs/ansible.md`, and the service row in `docs/service-catalog.md`. Verify the table names no real VM ID, MAC or address.
- [x] 6.3 Update the recovery ordering docs to include the new Role's Golden image dependency and its data directory; verify a reader can reproduce the deployment from the page alone.

## 7. Review verification

- [x] 7.1 Run the full Role playbook twice on the new guest. Verify the first run reaches a working dashboard and chat, and the second run reports zero changed tasks.
- [ ] 7.2 Run `terraform plan` in every other Stack and verify no changes; verify the new Stack still plans clean after apply.
- [ ] 7.3 Verify removal is scoped: archive `/srv/services/hermes/data` first, then destroy only the Hermes Stack; verify every other Role still plans clean.
