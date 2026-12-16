# Design

## Context

See `proposal.md - Why`. What exists today, read from the working tree and the live system on 2026-12-15:

- `compose_services` deploys a `monitoring` project to coreservices (and the throwaway `cs_test`): cAdvisor on host port 8080 and Grafana on host port 9100 mapped to 3000, with anonymous Admin and no login form. Its comment says Prometheus and Redis are in the old `CoreServices/monitoring.docker.compose.yml` but not running. The live Grafana (11.1) has one data source, Prometheus on coreservices port 9090, which does not answer, and one dashboard imported from grafana.com 893 with no panels in the current format.
- No other guest answers on 9100, 8080, 9090, 9221 or 3100. The two Proxmox nodes answer on 8006.
- `baseline` owns packages, SSH, `ufw` (rules from `baseline_ufw_rules`, each `{port, proto, rule, from_ip, comment}`) and fail2ban. It has no exporter.
- `modules/vm-cloudinit` takes `profile` or explicit `cores`, `memory`, `disk_size`, plus `on_boot` and `started`. The `k3s-main` Stack exposes `on_boot` and `started` per node.
- Live memory (audit login): the primary node uses 29.1 of 31.2 GiB with 11 GiB swap in use; the second node uses 13.2 of 15.4 GiB with 1.7 GiB free. `k3s-control-01` holds 2 GiB there; both k3s workers are stopped. The module disables ballooning, so a guest holds its whole allocation.
- The controller's `group_vars/dns/records.yml` lists 26 live and 21 planned DNS names with descriptions; it is gitignored and holds addresses. The `strata` record is stale (Project Maya replaced Strata).
- The vault's `Deployed/VM-List.md` is from 2026-12-08 and misses later guests; targets come from inventory and the live API, not that note.

## Goals / Non-Goals

**Goals:**
- Data for the views the owner asked for: by VM and by service, under one overview.
- A monitor that keeps working when the node running most services fails.
- Every target, label and dashboard comes from the repository and the catalog; nothing is hand-built in the UI.

**Non-Goals:**
- Alerting and notification (next change).
- Logs, traces, application-level metrics beyond what the chosen exporters give.
- High availability of the monitoring guest itself.

## Decisions

**1. A dedicated guest on the second node, not coreservices.**
A prober on the same host as the services it checks cannot report that host's failure. The second node holds the controller, DNS-02, the bastion and PBS; coreservices and most service guests run on the primary node. Alternative: add Prometheus to the coreservices project (owner option A). Rejected by the owner. Alternative: Grafana stays on coreservices, the rest moves. Rejected: it keeps the anonymous Admin instance and splits the stack.

**2. Free memory by stopping k3s-control-01 through Terraform.**
The second node has 1.7 GiB free; the guest needs 2 GiB with ballooning off. The owner confirmed k3s can be shut down; with both workers stopped the control plane does no useful work. `started = false`, `on_boot = false` in the gitignored `k3s-main` tfvars; plan shows one in-place change. Alternative: an LXC container (uses only actual memory). Rejected: a new guest type outside `vm-cloudinit` and Baseline. Alternative: shrink pbs-01 or the controller. Rejected: PBS needs memory for verify and garbage collection.

**3. Size: 2 cores, 2048 MB, 32 GB.**
Expected load is about 20 host targets, cAdvisor on about 8 Docker hosts and about 35 probes, roughly 60 to 100 thousand series. Prometheus holds about 0.5 to 1 GiB at that size; Grafana, blackbox and the exporters about 250 MiB; the OS and Docker about 400 MiB. 30 days at a 30-second interval is about 10 to 15 GB. The `small` Profile (16 GB disk) is too small for the store, so the Stack sets the values explicitly. A creation precheck refuses to proceed with less than 2.5 GiB free on the node.

**4. One Compose project `observability` under `compose_services`.**
Prometheus, blackbox_exporter, prometheus-pve-exporter, a PBS exporter and Grafana run as containers, all images pinned by version tag in role defaults. Using `compose_services` reuses the templating, the Traefik label macro and the data-directory handling already in the repository. Alternative: a dedicated `monitoring` role with native packages. Rejected: two deployment styles for one stack. The project name `observability` avoids a clash with the old `monitoring` project during cut-over.

**5. node_exporter in Baseline, cAdvisor in the docker role, both default on.**
Every Linux guest gets Baseline, and every Docker host gets the `docker` role, so the exporters follow the guest without a per-guest list. node_exporter is installed as a native package and systemd unit, because it must see the host and must run on guests without Docker (pbs-01, the controller, the bastion). cAdvisor runs as a container managed by the docker role. Both have an opt-out variable (`baseline_node_exporter_enabled`, `docker_cadvisor_enabled`). The cAdvisor host port is a variable whose default avoids 8080, which other projects use; a task checks the port is free on each Docker host before deploy.

**6. Exporter ports open to the monitoring guest only.**
Baseline adds `ufw` allow rules for the node_exporter port, and the docker role for the cAdvisor port, from `monitoring_source_address`, a single variable in the gitignored `group_vars/all/private.yml`. Docker publishes container ports past `ufw`, so cAdvisor publishes on the guest's address and the rule is backed by a `DOCKER-USER` chain entry that drops other sources. Alternative: rely on the LAN being trusted. Rejected: cAdvisor shows every container's name and the anonymous-access finding showed the cost of that stance.

**7. Hypervisor and backup views come from exporters with their own tokens.**
prometheus-pve-exporter reads both nodes with a new token `<user>@pve!prometheus` holding `PVEAuditor` on `/`. It covers guests that have no agent (Windows, TrueNAS, OPNsense) and stopped guests. The agent's audit login is not reused: a separate token can be revoked without cutting off the agent. The PBS exporter uses a PBS token with `Datastore.Audit`. Both tokens are created by the owner with root rights and stored in the gitignored `group_vars/monitoring/private.yml`.

**8. The service catalog is separate from the DNS records and keyed by DNS name.**
`group_vars/monitoring/services.yml` is committed and holds names only: service, check (`icmp`, `http`, `https`, `tcp:<port>`, `dns`), target host name, `expect` (`up`, `stopped`, `planned`), `tier` (1 to 3), `vm`, `stack`. Machines are a second list with the same fields minus `stack`. Ansible renders Prometheus file-based target lists on the monitoring guest, resolving each target host name to an address from the controller's private `records.yml` and inventory at deploy time. Alternative: a `probe:` field inside `records.yml`. Rejected: monitoring edits would redeploy DNS, and the records file is private while the catalog can be committed. A validation task fails the deploy when a catalog target has no address.

**9. Probes go to addresses, not through internal DNS.**
If both resolvers fail, probes that resolve names fail too and every service would look down. Rendering addresses at deploy time keeps one failure one signal. HTTPS probes set the host name for SNI and the Host header, so certificates and Traefik routing are still exercised. The DNS service itself is probed with a `dns` module query for a known internal name against each resolver.

**10. Tiers and the DNS pair are labels and recording rules.**
Every probe series carries `tier`, `expect`, `service`, `vm` and `stack` from the catalog. Recording rules compute per-service state (`up`, `down`, `off_by_design`, `unexpected_up`) and the DNS service state from both resolvers (`up`, `degraded`, `down`). The dashboards read these rules, so the next change's alerts reuse the same logic. Tier 1 probes run every 15 s, others every 60 s, exporters every 30 s.

**11. Dashboards as files, three of them, linked by variables.**
Homelab Overview, By Virtual Machine (`$node`, `$vm`) and By Service (`$service`). Panel links pass `var-vm` or `var-service`. JSON files live under the `observability` project templates and are provisioned read-only. The grafana.com 893 import is not carried over. Alternative: import community dashboards (1860 for node_exporter, 10347 for Proxmox). Accepted only as panel references: the community dashboards do not know the catalog labels.

**12. Grafana with a login, admin password from a gitignored file.**
`GF_AUTH_ANONYMOUS_ENABLED=false`, login form on, admin password from `grafana_admin_password` in `group_vars/monitoring/private.yml`. Keycloak single sign-on is left for later. Grafana is published through a Traefik router on the monitoring guest and keeps a DNS name `grafana`; the record moves from coreservices to the monitoring guest at cut-over.

**13. Cut-over, then retirement of the old project.**
The old project holds host port 9100 on coreservices (Grafana), which is node_exporter's default port. Order: deploy the new stack, verify it, retire the old project from coreservices and `cs_test`, then run Baseline on coreservices so node_exporter can bind. Until then coreservices opts out of node_exporter in its host variables.

### Decision record (from the exploration with the owner)

| # | Question | Options | Owner answer | Result |
|---|---|---|---|---|
| 1 | How should views be split? | One dashboard; by VM; by service | By services and by VMs | Overview plus By VM and By Service (decision 11) |
| 2 | Resources per what unit? | Per container; per Compose stack | Per Compose stack | Compose project label from cAdvisor (decision 5) |
| 3 | What gets a health check? | Compose stacks only; every user-facing thing | Every user-facing thing, ping for online and offline | Catalog with machine and service probes (decisions 8, 9) |
| 4 | Where do Prometheus and the prober run? | A: coreservices; B: dedicated guest; hybrid | B | `monitoring-01` on the second node (decision 1) |
| 5 | How to fit 2 GiB on the second node? | Stop k3s-control-01; LXC; shrink a guest; run anyway | k3s can be shut down | Terraform stop (decision 2) |
| 6 | How should alerts reach the owner? | Dashboards only; channel; Hermes; both | Both | Next change `homelab-alerting-responder` |
| 7 | May the agent act on its own? | Restart automatically; ask first | Ask with a plan if required; never automatic; depends on criticality | Change `homelab-remediation-plans`; tiers here (decision 10) |
| 8 | Tier of Immich | 2; 3 | 3 while in testing | Tier 3 |
| 9 | Does a Meridian outage matter? | yes; no | Yes, no production yet | Tier 2 |
| 10 | Tier of PBS | 2; 1 | 2 | Tier 2 |

## Risks / Trade-offs

- **[The monitoring guest is a single point]** → Its failure silences every check. The next change adds a heartbeat watched from outside the guest. Until then the overview shows stale data age.
- **[Second node memory stays tight]** → About 1.7 GiB stays free after the swap of k3s for monitoring. Starting Barkeith (6 GiB) on that node is not possible. The precheck refuses creation below 2.5 GiB free.
- **[cAdvisor overhead]** → cAdvisor can use 100 to 200 MB and some CPU on busy hosts. Housekeeping interval is raised and unused metric groups are disabled in the role defaults.
- **[Docker bypasses ufw]** → Published container ports skip `ufw`. The `DOCKER-USER` rule in decision 6 closes cAdvisor to other sources; a task verifies it from a non-monitoring host.
- **[Baseline and docker changes touch every guest]** → Every Live VM gets a new listener. Check mode first on two guests, then real runs with `live_apply`, one role group at a time.
- **[Port 9100 on coreservices]** → Old Grafana holds it. Coreservices opts out of node_exporter until the old project is retired (decision 13).
- **[Catalog drifts from reality]** → A service added without a catalog entry is invisible. The catalog validation runs in every `observability` deploy, and the docs make the catalog entry part of adding a service.
- **[Stale `strata` record]** → The model gateway entry uses its current name; fixing the DNS record is outside this change.
- **[Primary node already in swap]** → This change makes it visible but does not fix it.

## Migration Plan

1. Stop k3s-control-01 through `k3s-main` (plan, apply, plan clean). Read the second node's free memory.
2. Owner creates the Proxmox and PBS read-only tokens and stores them in the gitignored file on the controller.
3. Create the `monitoring` Stack, precheck, apply; add the host to the inventory; Baseline; Docker.
4. Write the catalog; validate it; deploy `observability`; check targets in Prometheus.
5. Roll out node_exporter and cAdvisor: check mode on two guests, then each role group (coreservices last, opted out).
6. Verify the three dashboards against known states (a stopped guest, a running service, one DNS resolver).
7. Move the `grafana` DNS name, retire the old project, enable node_exporter on coreservices.
8. Rollback: the old project is only removed in step 7; before that, destroying the `monitoring` Stack and setting the two opt-out variables false returns every guest to today's state. k3s-control-01 restarts by setting `started = true`.

## Open Questions

- Exact cAdvisor host port default, chosen after reading the ports in use on each Docker host (task 4.1). It does not change the approach.

## Amendments during apply

- **cAdvisor uses host networking, not a published port with a `DOCKER-USER` rule (decision 6).** With `network_mode: host`, `ufw` filters the port like any host service, so the "only the monitoring guest" rule needs no extra iptables chain or boot-time unit. The port is 9338 (task 4.1). Because it does not clash with the old cAdvisor on 8080, coreservices gets the new cAdvisor at once; only node_exporter waits for the old Grafana to release 9100 (decision 13).
- **Grafana is served directly on port 3000, not through Traefik (decision 12).** The `routing` and `routing_dns` Traefik projects need hand-supplied static config, dynamic config and `acme.json`, which are not in the repository, so a Traefik on monitoring-01 would need certificate material this change does not have. Grafana keeps a login and anonymous access off; the old Grafana it replaces was plain HTTP too. Moving Grafana behind Traefik with TLS is left for the Keycloak single sign-on follow-up.
- **The exporter tasks are tagged (`node_exporter`, `cadvisor`) and the Live VM guard play is tagged `always`.** The rollout runs only those tasks on Live VMs, so the Baseline `apt upgrade` does not run as a side effect, and the guard still refuses a real tagged run without `live_apply`.
- **ai-sandbox-01 gets cAdvisor from its own play.** It runs Docker but the docker role does not manage it; the play includes only the role's `cadvisor` task file.
- **Config files are written in place.** `prometheus.yml`, `blackbox.yml` and `alertmanager.yml` are single-file bind mounts. A file replaced by a new inode is not seen by the container, so the three tasks use `unsafe_writes` (found 2026-12-16 when the internal domain changed and the DNS probe kept the old name).
- **The internal domain changed during apply** from `mangolabs.internal` to `homelab.mangolabs.co` (another session's AdGuard work, 02:01 UTC). The catalog, probe names and Host headers follow `compose_services_domain`, so a redeploy is enough; the old name no longer resolves.
- **Traefik in front of Grafana (owner request).** Reverses the earlier "Grafana direct on 3000" amendment: Traefik is now a standard role project, Grafana listens on 127.0.0.1 and monitoring-01 is reachable on 443 only. The static config and certificate store the repo lacked are now generated (`templates/traefik/`), so a new guest needs no hand-made files. Routes come from files, not the Docker socket, so the proxy cannot control Docker.
- **`acme.json` is root-owned.** The container drops every capability; without `DAC_OVERRIDE` root cannot read a 0600 file of another user. Found when the first certificate order failed with `permission denied`. A missing `force: false` copy also skips ownership, hence a separate `file` task.
- **node_exporter as a container on monitoring-01.** The apt package is removed and the exporter joins the observability project. The systemd collector needs Docker's AppArmor profile relaxed for that one container (the default profile blocks its D-Bus call); the alternative was a "0 failed units" panel that cannot tell healthy from blind. Switch: `observability_node_exporter_systemd`.
- **monitoring-01 joined the tailnet** (reverses LAN-only). A tailnet caller of the resolvers gets the tailnet address, a LAN caller the LAN address.

