# Proposal

## Why

The Homelab has a Grafana but no working metrics pipeline. The `monitoring` Compose project on coreservices runs Grafana and cAdvisor; Grafana's only data source is a Prometheus that is not running, and its one dashboard (an old import of grafana.com 893) has no panels in the current format. No other guest or node exposes metrics, nothing checks whether a service answers, and nothing alerts. The gap is real today: the primary Proxmox node runs with 11 GiB of swap in use and running guests allocated 42.8 GiB on a 31 GiB host, and nobody was told. The owner wants one place that shows every node, every virtual machine and every user-facing service, split by VM and by service.

This change builds the foundation: collection, health checks and dashboards. Alerting and the Hermes responder are the follow-up change `homelab-alerting-responder`; approved remediation plans are `homelab-remediation-plans`.

## What Changes

- Stop `k3s-control-01` through the `k3s-main` Stack (`started = false`, `on_boot = false`) to free 2 GiB on the second node. Both k3s workers are already stopped; the owner confirmed k3s can be shut down.
- Add a new Standard VM `monitoring-01` on the second node with a Terraform Stack `terraform/homelab/stacks/monitoring/` on `modules/vm-cloudinit` (2 cores, 2048 MB, 32 GB). The second node is chosen so the monitor does not share a node with coreservices and most service guests.
- Run Prometheus, blackbox_exporter, the Proxmox VE exporter, a PBS exporter and Grafana on `monitoring-01` as a new Compose project `observability` under the `compose_services` role.
- Add node_exporter to the Baseline role (opt-out, default on) and cAdvisor to the `docker` role (opt-out, default on), each reachable only from `monitoring-01`.
- Add a service catalog, `ansible/inventory/group_vars/monitoring/services.yml`, that names every user-facing service with its health check, expected state, criticality tier, host VM and Compose stack. Probe targets are rendered from it.
- Provision three Grafana dashboards as files: Homelab Overview, By Virtual Machine and By Service, linked to each other.
- Grafana requires a login. The anonymous Admin setting is not carried over.
- Retire the `monitoring` Compose project on coreservices after the new Grafana is verified. **BREAKING** for anyone using the old Grafana address on coreservices; it moves to `monitoring-01`.

## Capabilities

### New Capabilities
- `homelab/monitoring-vm`: the monitoring guest on the second node, the k3s shutdown that makes room for it, its memory budget and scoped destruction.
- `homelab/metrics-collection`: host, container, hypervisor and backup metrics from every node and Linux guest, labelled by VM, role and Compose stack, readable only by the monitoring guest.
- `homelab/service-health-checks`: the service catalog with expected state and criticality tier, machine and service probes, and the DNS resolver pair rule.
- `homelab/monitoring-dashboards`: the overview, by-VM and by-service dashboards, their drill links, provisioning as code and the Grafana login.

### Modified Capabilities
None. `openspec/specs/` is still empty.

## Impact

- New files: `terraform/homelab/stacks/monitoring/`, `ansible/roles/compose_services/templates/projects/observability.yml.j2` and its config templates (Prometheus, blackbox, Grafana provisioning, dashboards), `ansible/inventory/group_vars/monitoring/main.yml`, `ansible/inventory/group_vars/monitoring/services.yml`, `ansible/inventory/group_vars/monitoring/private.example.yml`, `docs/monitoring.md`, `docs/guides/Guide-Prometheus-and-Grafana.md`.
- Changed files: `terraform/homelab/stacks/k3s-main` gitignored `terraform.tfvars` (owner input), `ansible/roles/baseline/` (node_exporter), `ansible/roles/docker/` (cAdvisor), `ansible/inventory/generate.py` (`ROLE_GROUPS`), `ansible/playbooks/site.yml`, `ansible/inventory/group_vars/coreservices.yml` and `cs_test.yml` (drop `monitoring`), `ansible/roles/compose_services/templates/projects/monitoring.yml.j2` (removed), `CoreServices/monitoring.docker.compose.yml` (removed), docs listed in tasks.
- New secrets, all gitignored: the Grafana admin password, a Proxmox API token with the `PVEAuditor` role for the exporter, and a PBS API token with `Datastore.Audit`. The two tokens are created by the owner (root rights).
- Every Linux guest gets one new listener (node_exporter) and every Docker host a second (cAdvisor). Live VMs need `-e live_apply=true` for the Baseline and docker runs.
- Memory: the second node stays at about 1.7 GiB free (k3s-control-01 releases 2 GiB, `monitoring-01` takes 2 GiB). Starting Barkeith (6 GiB) on that node stays impossible without other changes.

## Out of scope

1. Alert rules, Alertmanager, notification channels and the Hermes responder (change `homelab-alerting-responder`).
2. Remediation, rollback, image version records (change `homelab-remediation-plans`).
3. Logs (Loki or similar).
4. Agents inside Windows, TrueNAS or OPNsense guests. They are covered by the Proxmox exporter and ping only.
5. Metrics inside k3s. The cluster is stopped.
6. Fixing the primary node's memory overcommit. This change makes it visible; reducing it is a separate decision.
7. Single sign-on for Grafana through Keycloak.
