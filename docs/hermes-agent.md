# Hermes Agent

A dedicated Standard VM Role for Nous Research's Hermes Agent. Terraform creates the guest from the Golden image; Ansible deploys the gateway and dashboard as one Docker Compose service.

## Inputs

The real values live in gitignored files; committed files contain placeholders only.

- `terraform/homelab/stacks/ai-sandbox-02/terraform.tfvars`: Proxmox endpoint/token, node, VM ID, name, Golden image template ID, MAC, static IPv4 address, gateway, DNS and SSH keys.
- `ansible/inventory/host_vars/ai_sandbox_02.yml`: image tag, provider, model, base URL, dashboard username/port and API-server switch.
- `ansible/inventory/group_vars/all/private.yml`: `hermes_model_api_key`, `hermes_dashboard_password`, `hermes_dashboard_secret`, optional `hermes_api_server_key`.
- `ansible/inventory/connection.yml`: the `ai_sandbox` group SSH user and key.

## Create

1. Copy the Stack's `terraform.tfvars.example` to `terraform.tfvars` and fill it.
2. `terraform init -backend=false`, `terraform validate`, then plan the new Stack. The plan adds exactly one guest (4 cores, 8192 MB, 32 GB) and changes nothing else.
3. Apply; the first apply waits for the guest agent, which Baseline installs, so run the playbook from the controller at the same time. Verify the guest boots, cloud-init creates `administrator`, the static address, and SSH with the Role key.
4. Run `python3 ansible/inventory/generate.py`; the host appears as `ai_sandbox_02` in the `ai_sandbox` group (a Live VM, so real runs pass `-e live_apply=true`).
5. From the controller, `ansible-playbook playbooks/site.yml --limit ai_sandbox_02 -e live_apply=true --diff`.

## Configure

`site.yml` runs Baseline, then Docker, then the `hermes_agent` role. The role:

- creates `/srv/services/hermes/data` owned by `administrator` (0700);
- renders `config.yaml`, `.env` (0600) and `compose.yml`;
- maps the admin uid/gid into `HERMES_UID` / `HERMES_GID`;
- sets `agent.reasoning_effort` from `hermes_reasoning_effort`; some gateways reject `medium`, so the default is `high`;
- starts `docker compose up -d`.

The dashboard is enabled with basic auth and published on 9119. The API server is off unless `hermes_api_server_enabled` and an `API_SERVER_KEY` of at least 8 characters are set.

`config.yaml` and `.env` are seeded once and belong to Hermes afterwards: the container appends `_config_version` and an `API_SERVER_KEY` at start, so a re-run leaves them alone and reports no change. To apply a changed model, key or port, delete that file on the guest and re-run the role.

## Verify

- `docker compose ps` shows `hermes` running.
- `curl -s http://<guest>:9119/api/status` returns `auth_required: true` and lists `basic`.
- An unauthenticated dashboard request gets the login/refusal page; an authenticated request loads.
- A chat turn in the dashboard returns a response from the declared model.
- Re-running the role reports no changed tasks; reboot restores the container.

## Upgrade

The image tag is explicit; `stable` is the placeholder, and a versioned tag or digest is the production pin. Before changing the tag, back up `/srv/services/hermes/data`, then re-run the role. The data mount keeps sessions, skills and config across the image change.

## Rollback

Archive `/srv/services/hermes/data`, then destroy only the `ai-sandbox-02` Stack. Do not destroy other Stacks; the new guest is additive and not a Live VM.

## Secrets and exposure

- `.env` is mode 0600, owned by `administrator`; no real secret is committed.
- Dashboard access is LAN-only, authenticated, and not tunnelled or publicly exposed.
- API server, when enabled, is a deliberate exposure with a key and a firewall rule; it is not part of the default deployment. Turning it off again means deleting `config.yaml` / `.env` (they are seed-once), re-running the role, and deleting the 8642 rule by hand because the baseline role only adds rules.
- Data backup is required before an upgrade or destructive reset; backup coverage belongs to the storage work.
