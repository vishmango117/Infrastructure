# Tasks

## 1. Prerequisites and inputs

- [x] 1.1 Confirm the prerequisite layers exist: `terraform/homelab/modules/vm-cloudinit`, `terraform/homelab/stacks/ai-sandbox-02`, a Golden image template on the intended node, the `docker` role and a working `ansible/inventory/generate.py`. Verify by reading the module variables, listing the Stacks, and running the generator once.
- [x] 1.2 Do the tailnet prerequisites in the Tailscale admin console: enable MagicDNS and HTTPS certificates. The owner joins the guest to the tailnet by hand (`tailscale up`), so no auth key is needed. Verify the console shows both settings on and no key is written to any file in the repository.
- [x] 1.3 Add placeholders for the seven new secrets to `ansible/inventory/group_vars/all/private.example.yml` (`rakazo_postgres_password`, `rakazo_postgres_app_password`, `rakazo_better_auth_secret`, `rakazo_encryption_key`, `rakazo_screen_proxy_secret`, `rakazo_sandbox_supervisor_token`, `tailscale_auth_key`), each with the command that generates it. (`tailscale_auth_key` stays optional: the role reads it only when the guest is not yet on the tailnet.) Verify the example holds only `replace-me` values and that `gitleaks` reports no finding.
- [x] 1.4 Fill the gitignored `private.yml` with real values and add the `ai_sandbox` entry check in `connection.yml`. Verify `git status` shows no change to a tracked secret file and `git check-ignore` lists both files.

## 2. Terraform Stack

- [x] 2.1 Create `terraform/homelab/stacks/ai-sandbox-03/` from `ai-sandbox-02`: `main.tf` with one `module "guest"` on `modules/vm-cloudinit` and `profile = "medium"`, plus `variables.tf`, `providers.tf`, `versions.tf` and `terraform.tfvars.example` with placeholders only. Verify the comments state the shape choice and the Profile reason.
- [x] 2.2 Create the gitignored `terraform.tfvars` with node, VM ID, name, template ID, MAC, address, gateway, DNS and SSH keys. Verify `git check-ignore` lists it and the example has no real identity.
- [x] 2.3 Run `terraform init -backend=false` and `terraform validate` in the new Stack. Verify both succeed.
- [x] 2.4 Run `terraform plan`. Verify it adds exactly one guest with 2 cores, 4096 MB and 32 GB, and that `terraform plan` in `ai-sandbox-01` and `ai-sandbox-02` shows no change. (`ai-sandbox` already plans 1 to add before this change: its guest was deleted in Proxmox outside Terraform. This change does not touch it.)
- [x] 2.5 Apply the plan. Verify the guest boots, cloud-init creates `administrator`, the static address is set and `ssh -i <role-key> administrator@<guest> true` works.

## 3. Inventory and playbook wiring

- [x] 3.1 Add `"ai-sandbox-03": "ai_sandbox"` to `ROLE_GROUPS` in `ansible/inventory/generate.py` and regenerate `hosts.yml`. Verify `ai_sandbox_03` appears in `ai_sandbox` with its address, node and VM ID, and that no existing host entry changes.
- [x] 3.2 Add `ansible/inventory/host_vars/ai_sandbox_03.yml` with the non-secret settings: Rakazo image tag and upstream ref, tailnet host name, LAN web bind address, `baseline_ufw_rules` for port 5173 from the LAN CIDR, and `baseline_ssh_from`. Verify the committed file holds placeholders only and the host variables override the group's DSH rules.
- [x] 3.3 Extend the Docker play in `ansible/playbooks/site.yml` to run on `ai_sandbox_03`, and add Tailscale and Rakazo plays scoped by `inventory_hostname == 'ai_sandbox_03'`. Verify `ansible-playbook --list-tasks --limit ai_sandbox_03` shows Baseline, Docker, Tailscale, Rakazo in that order. (`--list-tasks` does not evaluate `when`, so the hostname skips of `dsh_stack` and `hermes_agent` are checked in 3.4.)
- [x] 3.4 Run `ansible-playbook playbooks/site.yml --limit ai_sandbox_03 --check --diff` without `live_apply` and then with `-e live_apply=true`. Verify the first run stops at the guard, the second run reaches Baseline, and `dsh_stack` and `hermes_agent` are skipped by hostname.
- [x] 3.5 Run Baseline and Docker for real on the guest with `-e live_apply=true`. Verify the guest agent is running, `ufw status` lists SSH and port 5173 from the LAN CIDR only, and `docker version` reports a server version of 26 or newer. If the version is older, set `docker_package_source: docker` for this host and re-run.

## 4. Tailscale role

- [ ] 4.1 Create `ansible/roles/tailscale/` with `defaults/main.yml` and `tasks/main.yml`: add the vendor apt repository, install the package, assert a non-placeholder `tailscale_auth_key` only when `tailscale status --json` is not `Running`, and run `tailscale up --authkey ... --hostname ...` with `no_log`. Verify a missing key stops the role by variable name and a joined guest reports no changed task.
- [x] 4.2 Add the `tailscale serve --bg --https=443` task for the Rakazo web target, guarded by a `tailscale serve status` check, and fail with the admin-console message when HTTPS certificates are off. Verify `tailscale serve status` shows one tailnet-only HTTPS entry and no Funnel entry.
- [x] 4.3 Run the role on the guest twice. Verify the guest appears on the tailnet under its host name, the second run reports zero changed tasks, and `tailscale ip -4` returns an address in `100.64.0.0/10`.
- [ ] 4.4 Add `docs/guides/Guide-Tailscale.md` (install, join, serve, status, remove from tailnet) and link it from `docs/guides/Guide-Start-Here.md` and `Guide-Model-Gateway-and-Tailscale.md`. Verify each command in the guide runs as written on the guest.

## 5. Rakazo role

- [x] 5.1 Pick the latest stable upstream release tag and record it as the pinned ref variable. Download `docker-compose.images.yml`, `.env.images.example` and `restrict-computer-egress.sh` at that ref into `ansible/roles/rakazo/files/`. Verify the Compose file still publishes `RAKAZO_WEB_BIND` and reads `RAKAZO_EXTRA_AUTH_ORIGINS` and `RAKAZO_ALLOWED_HOSTS`, and that `files/UPSTREAM_REF` names the ref and the role refuses to run when it differs from `rakazo_upstream_ref`. (The copies stay verbatim, so the ref is recorded in `UPSTREAM_REF` and not in a header comment.)
- [x] 5.2 Create `ansible/roles/rakazo/` with `defaults/main.yml` and `tasks/main.yml`: assert Docker Engine 26 or newer, assert the six secrets are non-empty and not `replace-me`, create the project directory, and render the project `.env` at mode 0600. (Every value comes from variables and nothing is generated on the guest, so the file is declarative and a changed origin or sign-up switch applies on the next run.) Verify an old engine and a placeholder secret each stop the role by name.
- [x] 5.3 Render the `.env` origins: `BETTER_AUTH_URL`, `WEB_ORIGIN` and `API_URL` from `https://<tailnet-name>`, `RAKAZO_HOST` from the tailnet name, `RAKAZO_EXTRA_AUTH_ORIGINS` from `http://<lan-ip>:5173`, `RAKAZO_ALLOWED_HOSTS` from the LAN address and tailnet name, `RAKAZO_WEB_BIND` from the LAN address, `SIGNUPS_ENABLED` and `SIGNUP_ALLOWLIST`. Verify `docker compose config` passes and shows the web port bound to the LAN address only.
- [x] 5.4 Install the egress ruleset after Docker and before the Compose project, with a read-only presence check that re-applies the rules when they are missing and an opt-in variable for open egress that records its mode. Verify `iptables -S DOCKER-USER` shows the drops and survives `ufw reload` and a reboot.
- [x] 5.5 Add the `docker_compose_v2` task and a guard that refuses to remove volumes unless `rakazo_confirm_data_reset` is true. Verify `docker compose ps` shows every service running and a run with a volume-removing change is refused without the variable.
- [x] 5.6 Run the Rakazo role twice. Verify the first run reaches a working sign-in page on the LAN origin and the second run reports zero changed tasks.
- [ ] 5.7 Add `docs/rakazo.md` (create, configure, verify, upgrade, sign-up switch-off, egress opt-in, rollback, secret locations). Verify a reader can reproduce the deployment from the page alone.

## 6. Reachability, exposure and data checks

- [x] 6.1 List the guest's listening sockets and scan it from a second LAN host. Verify port 5173 is bound to the LAN address only, only SSH and 5173 answer, and the API, database and supervisor ports do not.
- [ ] 6.2 With `ufw` enabled, connect to the guest over SSH and open the tailnet HTTPS name from a tailnet device that is not on the LAN (for example a phone on mobile data). Verify both work. If either fails, add the `before.rules` entry in the `tailscale` role and re-run.
- [ ] 6.3 Create the owner account on the guest with the bootstrap command (docs/rakazo.md), then try to register a second address in the web interface. Verify the owner signs in at the tailnet origin and the web registration is refused.
- [ ] 6.4 (Result: the LAN HTTP origin accepts the sign-in request but a browser drops the `Secure` session cookie, so it cannot hold a session. Browser sign-in works over the tailnet HTTPS address only.) Sign in over the LAN origin from a LAN device. Verify there is no `INVALID_ORIGIN` error and the session persists after a page reload. If the session does not persist, swap the canonical and extra origins as decision 8 in `design.md` describes and re-verify.
- [ ] 6.5 Connect a model provider in the Rakazo interface, create one bot and open its computer. Verify the screen is not blank on both origins and the bot answers a prompt.
- [ ] 6.6 From the bot computer, try to reach a LAN address and the Docker host. Verify both fail and a public site loads.
- [x] 6.7 Reboot the guest. Verify it rejoins the tailnet, the published service answers on both origins, and the egress drops are present.
- [ ] 6.8 Raise the image tag variable to the next release, re-run the role, and then lower it again. Verify the database, bot files and audit log are unchanged after each run.
- [x] 6.9 Set the registration switch on and off, re-run the role each time, and verify the containers show `SIGNUPS_ENABLED` as set. (Verified off, then on; with it on, a throwaway account registered over the tailnet origin and was deleted.)
- [ ] 6.10 Run `terraform plan` in every other Stack and `gitleaks` over the repository. Verify no Stack shows a change and no real secret, address or ID appears in a committed file.

## 7. Documentation

- [x] 7.1 Update `docs/ansible.md` (Role-to-playbook map), `docs/service-catalog.md` (Rakazo row with the LAN and tailnet origins as placeholders), `docs/proxmox-inventory.md` (`ai-sandbox-03` row), `docs/recovery-runbook.md` (rebuild order: Golden image, Terraform, Baseline, Docker, Tailscale, Rakazo, and restore of the volumes and `private.yml`) and `docs/security.md` (supervisor socket, restricted egress, sign-up allowlist, LAN plain-HTTP origin). Verify none of them names a real VM ID, MAC or address.
- [ ] 7.2 Run the vault export (see README, section Documentation) and update the hand-written vault notes: add `Decisions/Decision-Rakazo-AI-Sandbox-03.md` with status, task count and any change made after deployment, link it from `Decision-Rakazo-Agent-VM.md`, and update `Deployed/Known-Issues.md` with the LAN HTTP origin and the Docker-bypasses-ufw note. Verify the notes hold no address or secret.

## Workflow follow-up

- Archive the change after the owner confirms the verification results, following `openspec/config.yaml` archive guidance (update the Decision note first).
- Decide with the owner whether `rakazo-agent-vm` stays open, shrinks to the Cloudflare and `llmster` parts, or closes.
