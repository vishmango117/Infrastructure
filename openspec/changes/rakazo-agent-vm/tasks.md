# Tasks

## 1. Prerequisites and inputs

- [ ] 1.1 Confirm the prerequisite layer from `homelab-terraform-rebuild` is present (`modules/vm-cloudinit`, a Golden image template on the intended node, working `inventory/generate.py`); verify by reading the module inputs, listing templates via the Proxmox API read-only, and running the generator for an existing Role
- [ ] 1.2 Record this guest's private inputs (node, VM ID, MAC address, static address, admin user) in a gitignored `terraform.tfvars` copied from a new `.example`; verify `git status` shows only the `.example` and that the example contains placeholders only
- [ ] 1.3 Add the Role's gitignored Ansible inputs (SSH key path, per-project env map with Rakazo secret placeholders, tunnel hostnames, Cloudflare credential references) to `group_vars` plus committed `.example`; verify a scan of committed files reports no real secret and every placeholder is named

## 2. Terraform Stack (homelab/agent-workbench)

- [ ] 2.1 Create `terraform/homelab/stacks/agent-workbench/` from `stacks/_template`, using `modules/vm-cloudinit` with tags, admin user, static address and gateway; verify `terraform init -backend=false` and `terraform validate` pass
- [ ] 2.2 Set explicit `cores`, `memory` and `disk_size` for model serving instead of a Profile; verify `terraform plan` shows exactly one new guest with those values and no changes to other Stacks' guests
- [ ] 2.3 Add the sizing rationale and the shape choice (new guest + template on node → cloud-init) as comments in the Stack and a row in `docs/homelab-vm-shapes.md`; verify the documented example plan matches what the Stack actually plans
- [ ] 2.4 Extend the inventory generator to emit an `agent_workbench` group with address, SSH user and key from this Stack's state; verify the generated `hosts.yml` lists one host whose address equals the Terraform output
- [ ] 2.5 Add the Role row (Kind, Stack, Shape, Terraform, Ansible) to `docs/proxmox-inventory.md`; verify the table names no real VM ID, MAC or address

## 3. Baseline and Docker on the new guest

- [ ] 3.1 Run `playbooks/baseline.yml` for real against the fresh guest (new guests are the documented exception to check-mode-only) and then again; verify key-only SSH works, password login is refused, ufw and fail2ban are active, and the second run reports zero changed tasks
- [ ] 3.2 Run the `docker` role and assert Docker Engine ≥ 26 with Compose v2 API 1.45 (Rakazo's bot-home subpath requirement); verify `docker compose version` and the daemon API version are reported, and the assertion fails loudly on an older engine
- [ ] 3.3 Record in `docs/ansible.md` that this Role is configured for real from the start; verify the Role-to-playbook map row matches the playbooks actually run

## 4. Headless model serving (homelab/local-model-serving)

- [ ] 4.1 Create an llmster role that installs a pinned version under the admin user and never re-runs the installer on reruns; verify `lms --version` reports the pinned value and a second role run changes nothing
- [ ] 4.2 Drive the served model set from a declared variable, downloading each with `lms get`; verify `lms ls` lists exactly the declared models after configuration
- [ ] 4.3 Add a systemd service (daemon up, load declared models, server start on the declared port) that starts on boot under the admin user; verify after reboot the models listing answers over loopback with no operator action
- [ ] 4.4 Bind the server to loopback only and prove isolation; verify `ss -ltnp` shows the port bound to 127.0.0.1 and a connection from another guest is refused
- [ ] 4.5 Enforce CPU/memory ceilings (CPU-only by default, GPU offload behind an explicit variable) and fail configuration naming the variable when the declared model cannot fit; verify a deliberately undersized ceiling produces that failure message
- [ ] 4.6 Document the daemon, its port, the model-set variable and the ceiling rules in `docs/`; verify a reader can reproduce the loopback listing command from the page alone

## 5. Rakazo deployment (homelab/rakazo-self-host)

- [ ] 5.1 Install the restricted computer egress ruleset after Docker and add an idempotency check that re-applies it when missing; verify `iptables -S DOCKER-USER` shows the drops, and that they are still present after a ufw reload and a reboot
- [ ] 5.2 Render Rakazo's published-images Compose project as `templates/projects/rakazo.yml.j2` from upstream `docker-compose.images.yml`, with image tag from a variable (never an assumed `latest`); verify the rendered file passes `docker compose config` and names the pinned tag
- [ ] 5.3 Template the mode-0600 `.env` from gitignored variables, failing if any startup secret still equals its placeholder (`POSTGRES_PASSWORD`, `POSTGRES_APP_PASSWORD`, `BETTER_AUTH_SECRET`, `ENCRYPTION_KEY`, `SCREEN_PROXY_SECRET`, `SANDBOX_SUPERVISOR_TOKEN`); verify a placeholder value stops the run by name and reruns keep existing values unchanged
- [ ] 5.4 Bring the stack up with web bound to loopback `127.0.0.1:5173`; verify the application, Postgres and supervisor containers are running and the origin answers on loopback only
- [ ] 5.5 Set `BETTER_AUTH_URL`, `WEB_ORIGIN`, `API_URL` and `RAKAZO_HOST` from one declared tunnel hostname; verify all four resolve to that HTTPS origin in the rendered env and sign-in works over the tunnel hostname once group 6 is done
- [ ] 5.6 Make upgrades non-destructive: raising the tag pulls new images while Postgres volume, bot homes and audit log persist, and any volume-deleting action requires explicit confirmation; verify after an upgrade the previously created data still reads back, and that a reset attempt without confirmation is refused
- [ ] 5.7 Document deployment, secret handling, restricted egress (including the ufw interaction), the manual first-signup step and the LAN-access opt-in consequence in `docs/service-catalog.md` plus a runbook section; verify each documented command runs as written on the guest

## 6. Tunnel access (homelab/tunnel-access)

- [ ] 6.1 Create a cloudflared role that runs one named tunnel per declared endpoint as a service, starting on boot, with hostnames from gitignored variables; verify two declared endpoints produce two services answering on their own hostnames and an undeclared running service has no tunnel
- [ ] 6.2 Fail clearly when the tunnel credential, DNS route or Access policy is missing, naming the operator's manual step; verify configuration stops without starting a half-configured tunnel and creates no DNS record itself
- [ ] 6.3 Require Cloudflare Access protection on every published hostname (browser challenge for interactive use, service token for scripted access); verify an unauthenticated request returns the Access challenge with no application content or model listing, and an authorised request reaches the intended service
- [ ] 6.4 Reject ephemeral tunnel URLs as a deployment origin; verify no generated quick-tunnel URL appears in rendered env files or docs, and origins always use declared hostnames
- [ ] 6.5 Audit that the guest opens no inbound path: no published port beyond loopback, no ufw allowance for these services, no registration with any LAN reverse proxy or resolver; verify a listener and rule audit from another guest shows nothing reachable off-guest
- [ ] 6.6 Document the operator's Cloudflare steps (tunnel create + credential handling, DNS route, Access policy) as manual prerequisites in `docs/`; verify the page lists them as steps this repository does not perform, with the exact failure message each omission produces

## 7. Model access wiring

- [ ] 7.1 Configure at least one Rakazo bot against llmster's local OpenAI-compatible endpoint and a declared model; verify that bot's requests are served by the guest's own server (model name in the response matches the declared model)
- [ ] 7.2 Configure Claude Agent SDK clients with one declared `ANTHROPIC_BASE_URL` plus key/auth token from gitignored variables, defaulting to Anthropic's API; verify a minimal agent run completes and no credential appears in committed files or world-readable paths
- [ ] 7.3 Gate the Anthropic-Messages bridge (LiteLLM-style) behind an explicit off-by-default variable, and refuse to claim local-model success without it; verify requesting a local model through the Agent SDK with the gateway disabled produces that refusal message rather than a confusing upstream error
- [ ] 7.4 Document both paths, including which is in use for this deployment and what changes when the bridge is enabled; verify the page's example configuration matches the rendered variables

## 8. Integration checks

- [ ] 8.1 Run the full Role playbook twice on a disposable guest built from the Golden image; verify the first run reaches a working stack, the second reports zero changed tasks, and every group's verification command still passes
- [ ] 8.2 Verify end-to-end access behaviour after reboot: tunnel hostnames answer (challenge unauthenticated, service over Access), model listing answers on loopback only, egress drops present, bot computers start restricted; verify each check is recorded in the runbook with its expected output
- [ ] 8.3 Verify removal is confined to this Role: destroy the Stack after archiving `.env`, model cache and Compose volumes outside the repository, then confirm every other Role still plans clean; verify the archive exists before destruction

## Workflow follow-up

- Archive `rakazo-agent-vm` once review requirements are met, so its four new capabilities become main specs under `openspec/specs/homelab/`.
- Re-check `docs/proxmox-inventory.md`, `docs/ansible.md` and the recovery ordering docs against the archived specs after archive.
