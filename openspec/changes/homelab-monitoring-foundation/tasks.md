# Tasks

## 1. Make room: stop k3s-control-01

- [x] 1.1 On the controller copy of the gitignored `terraform/homelab/stacks/k3s-main/terraform.tfvars`, set `started = false` and `on_boot = false` for `k3s-control-01` (back the file up first). Run `terraform plan`. Verify it shows exactly one in-place change on that guest and no destroy.
- [x] 1.2 Apply, then run `terraform plan -detailed-exitcode` in `k3s-main`. Verify the exit code is 0, the guest is stopped with `onboot` off in its Proxmox config, and the second node's free memory read from `/nodes/<n>/status` is at least 2.5 GiB.
- [x] 1.3 Add a note to `docs/guides/Guide-K3s.md` that the cluster is stopped through Terraform and how to start it again. Verify the documented `started = true` path matches the variable names in `stacks/k3s-main/variables.tf`.

## 2. Owner inputs and secrets

- [ ] 2.1 Owner creates a Proxmox API token `<user>@pve!prometheus` with role `PVEAuditor` on `/` (privilege separation on) and a PBS token with `Datastore.Audit` on the datastores. Verify with a GET to `/access/permissions` for the PVE token (audit rights only) and a `datastore list` call with the PBS token, and that a PVE write call returns 403.
- [x] 2.2 Add `ansible/inventory/group_vars/monitoring/private.example.yml` with placeholders for `grafana_admin_password`, the two tokens and `monitoring_source_address` (in `group_vars/all/private.example.yml`), and create the real gitignored files on the controller. Verify `git check-ignore` lists the real files, the examples hold only `198.51.100.x` and placeholder strings, and `gitleaks` reports nothing.

## 3. Monitoring guest

- [x] 3.1 Create `terraform/homelab/stacks/monitoring/` from `stacks/bastion`: one `module "guest"` on `modules/vm-cloudinit` with `cores = 2`, `memory = 2048`, `disk_size = 32`, node and template from gitignored `terraform.tfvars`, comments stating why the size and node were chosen. Verify `terraform init -backend=false`, `validate` and `fmt -check` pass in the Podman container.
- [x] 3.2 Add a memory precheck (a script under `scripts/` or a documented `pvesh`/API call in `docs/monitoring.md`) that reads the node's free memory and refuses below 2.5 GiB. Verify it refuses when the threshold is set above the current free value and passes at 2.5 GiB after task 1.2.
- [x] 3.3 Run the precheck, then `terraform plan` and apply. Verify the plan adds exactly one guest on the second node, the guest runs, `ssh monitoring-01` works with the new role key, a `Host monitoring-01` block exists in the Mac's `~/.ssh/config`, and `plan -detailed-exitcode` exits 0 in two other Stacks.
- [x] 3.4 Add `"monitoring": "monitoring"` to `ROLE_GROUPS` in `ansible/inventory/generate.py` (not in `live_vms`), add the host to `hosts.yml` on the controller, and add plays for Baseline, Docker and `compose_services` to `site.yml` for the group. Verify `ansible-playbook --list-tasks --limit monitoring` lists those roles only and the inventory diff on the controller shows only additions.
- [x] 3.5 Run `site.yml --limit monitoring` twice. Verify the second run reports `changed=0`.

## 4. Exporters on every guest

- [x] 4.1 Read the published ports on every Docker host (`docker ps --format '{{.Ports}}'` over Ansible ad hoc) and choose the cAdvisor host port default. Record the choice and the hosts checked in `docs/monitoring.md`. Verify no Docker host already uses the chosen port.
- [x] 4.2 Add node_exporter to `ansible/roles/baseline` behind `baseline_node_exporter_enabled` (default true): native package or pinned release binary, systemd unit, `ufw` allow from `monitoring_source_address` only. Set it false in `host_vars` for coreservices until task 7.3. Document the variable in `docs/ansible.md`. Verify `ansible-lint` passes, check mode on `dns_01` and `ai_sandbox_03` shows only the exporter additions, and `--syntax-check` passes.
- [x] 4.3 Add cAdvisor to `ansible/roles/docker` behind `docker_cadvisor_enabled` (default true), image pinned by tag, published on the guest address, with a `DOCKER-USER` rule that drops sources other than `monitoring_source_address`, housekeeping interval raised and unused metric groups disabled. Coreservices keeps it off until task 7.3. Document it in `docs/ansible.md` and `docs/guides/Guide-Docker-and-Compose.md`. Verify `ansible-lint` passes and check mode on one Docker host shows only the cAdvisor additions.
- [x] 4.4 Roll out by role group (non-Live first, then Live with `-e live_apply=true`): Baseline, then Docker. Verify from `monitoring-01` that each exporter answers, from the Mac that each exporter port is refused, and that a second run per group reports `changed=0`.

## 5. Service catalog and probes

- [x] 5.1 Write `ansible/inventory/group_vars/monitoring/services.yml` with every user-facing service and machine from the controller's `records.yml` (live and stopped entries; planned entries as `planned`), with `check`, `target`, `expect`, `tier`, `vm` and `stack`, using the tiers in the `service-health-checks` spec. Use the model gateway's current name, not `strata`. Verify a scan for IPv4 addresses finds none and every entry has every field.
- [x] 5.2 Add a validation step to the `observability` deploy that fails naming any catalog entry without a resolvable address in the private records or inventory, any unknown `check` type, and any tier outside 1 to 3. Verify it fails on a deliberately broken copy of the catalog and passes on the real one.
- [x] 5.3 Render Prometheus file-based target lists for blackbox from the catalog: `icmp` for machines, `http_2xx`/`https` with the service host name for web services, `tcp_connect` for others, a `dns` module query for each resolver, with labels `service`, `vm`, `stack`, `tier`, `expect`, and 15 s jobs for tier 1, 60 s for others. Verify the rendered files contain no target without labels and the blackbox config passes `blackbox_exporter --config.check`.
- [x] 5.4 Add recording rules for per-service state (`up`, `down`, `off_by_design`, `unexpected_up`) and the DNS pair state (`up`, `degraded`, `down`). Verify `promtool test rules` with cases for one resolver down, both down, a stopped guest off and a stopped guest answering.

## 6. Observability stack and dashboards

- [x] 6.1 Add `ansible/roles/compose_services/templates/projects/observability.yml.j2` with Prometheus (30 d retention, 30 s scrape), blackbox_exporter, prometheus-pve-exporter, the PBS exporter and Grafana, every image pinned by tag, Grafana behind the Traefik label macro, anonymous access off and the admin password from the private file. Add `ansible/inventory/group_vars/monitoring/main.yml` with `compose_services_projects: [routing, observability]`. Verify `docker compose config` validates the rendered file and `promtool check config` passes.
- [ ] 6.2 Deploy to `monitoring-01`. Verify every scrape target in Prometheus is `up` except those whose catalog entry expects `stopped`, the Proxmox exporter lists every guest on both nodes including Windows and stopped guests, PBS backup age metrics appear for backed-up guests, and an anonymous request to Grafana is redirected to the login page.
- [ ] 6.3 Add the three dashboards as JSON under the `observability` templates with provisioning files (read-only): Homelab Overview (default home), By Virtual Machine (`$node`, `$vm`) and By Service (`$service`), with drill links in both directions. Verify each spec scenario in `monitoring-dashboards`: a stopped-by-design guest is grey, a Linux guest shows in-guest panels, a Windows guest shows the no-agent note, Immich shows the `photo` stack containers, PBS shows probe history and host metrics, and a UI edit is reverted by the next deploy.
- [x] 6.4 Write `docs/monitoring.md` (architecture, catalog fields, adding a service, ports, tokens by file and variable name, precheck, rollback) and `docs/guides/Guide-Prometheus-and-Grafana.md`. Verify every command in the docs runs as written against the live stack.

## 7. Cut-over and retirement

- [x] 7.1 In the controller's `records.yml`, add a `monitoring-01` record for the new guest (and `monitoring` as an alias), move the `grafana` name to the monitoring guest, and redeploy the resolvers. Once the record exists, point the catalog's `monitoring-01` target at it and drop it from `monitoring_extra_addresses`. Verify `dig` against both resolvers returns the new targets, the Grafana login page loads by name, and after the vault export the address appears in `Deployed/DNS-Records.md` and `Deployed/VM-List.md`.
- [x] 7.2 Remove `monitoring` from `compose_services_projects` in `group_vars/coreservices.yml` and `cs_test.yml`, and delete `monitoring.yml.j2` and `CoreServices/monitoring.docker.compose.yml` from the repository. On the live coreservices guest the old Grafana and cAdvisor are NOT a separate project: they run inside the live `services` project with Jellyfin, Calibre-Web, Plex, Traefik and the Portainer agent, so `docker compose down` must not be used. Stop and remove only the `grafana` and `cadvisor` containers (owner approval first, Live VM), and remove their two service blocks from the live `services` compose file so a later `up -d` does not bring them back. Verify no `grafana` or old `cadvisor` container runs on coreservices, every other `services` and `immich` container is still running with an unchanged start time, and Jellyfin, Calibre-Web and Immich probes stay up.
- [x] 7.3 Remove the coreservices opt-outs and run Baseline and Docker on it. Verify node_exporter binds port 9100 there, cAdvisor answers on the chosen port, and both By VM and By Service views show coreservices data.
- [x] 7.4 Run `terraform plan -detailed-exitcode` in every Stack and `gitleaks` over the repository. Verify no Stack shows a change that did not exist before this change and no real secret or address is committed.

## 8. Documentation

- [x] 8.1 Update `docs/ansible.md` (role map, new variables, retired project), `docs/service-catalog.md` (monitoring rows, Grafana moved), `docs/proxmox-inventory.md` (`monitoring` row, k3s stopped), `docs/security.md` (exporter exposure, read-only tokens, Grafana login), `docs/operations-runbook.md` (checking the dashboards), `docs/guides/Guide-Home-Services.md` and `docs/guides/Guide-K3s.md`. In the vault update `Architecture/` (diagram and the monitoring note), add `Decisions/Decision-Homelab-Monitoring.md` with status, task count and the decision record, update `Infrastructure/Work-Tracking.md`, and run the vault export. Verify no repository doc names a real VM ID, MAC or address and the vault notes hold none either.

## 9. Reverse proxy, tailnet and containers (added during apply, owner request 2026-12-16)

- [x] 9.1 Join monitoring-01 to the tailnet with the `tailscale` role (tag `tag:homelab`); give `monitoring`, `grafana` and `monitoring-01` a tailnet address in the DNS masterlist and roll the resolvers out one at a time.
- [x] 9.2 Make Traefik a standard `compose_services` project: static config, file-provider routes from `compose_services_routes` (HTTP and TCP), a shared Cloudflare token variable, and a warning for guests with Compose projects and no proxy.
- [x] 9.3 Deploy Traefik on monitoring-01, prove the DNS challenge on Let's Encrypt staging, then issue the real wildcard certificate; Grafana is served on 443 and its port 3000 is closed (loopback only, probes and firewall moved).
- [x] 9.4 Run node_exporter as a container on monitoring-01 (`baseline_node_exporter_mode: container`), remove the native package, verify metric parity including the systemd collector.
- [x] 9.5 Document the convention (`Guide-Docker-and-Compose.md`, `monitoring.md`) and update the Decision note and Access-Links in the vault.
- [ ] 9.6 Owner: Split DNS for the home domain in the tailnet admin console (done 2026-12-16), then confirm the name opens from the Mac after a DNS cache flush.

## Workflow follow-up

- Start `homelab-alerting-responder` once task 6.2 passes; it reads the recording rules from task 5.4.
- Archive this change after the owner confirms the verification results, updating the Decision note first as `openspec/config.yaml` requires.
