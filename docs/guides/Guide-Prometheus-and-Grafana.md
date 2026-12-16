---
tags: [guide, prometheus, grafana, monitoring]
---
# Prometheus and Grafana

## What they are
Prometheus collects numbers over time ("metrics") by fetching them from small programs called exporters, and checks whether services answer through blackbox_exporter. Grafana draws those numbers as dashboards.

## How it is used here
- Everything runs on `monitoring-01` as the `observability` Compose project, deployed by the `compose_services` role. See `docs/monitoring.md` for the architecture, ports and secrets.
- Exporters: node_exporter on every Linux guest (host CPU, memory, disks, systemd units), cAdvisor on every Docker host (per-container use), the Proxmox VE exporter (every guest from the hypervisor side) and the PBS exporter (backups).
- The service catalog `ansible/inventory/group_vars/monitoring/services.yml` decides what is probed, its tier and its expected state.
- Grafana has three provisioned dashboards: Homelab Overview, by Virtual Machine, by Service.

## Everyday tasks
| Task | How |
|---|---|
| See what is down | Open the Overview; red is down, grey is off by design |
| Look at one guest | Overview > click the guest, or By Virtual Machine > choose it |
| Look at one service | Overview > click the service, or By Service > choose it |
| Add a service | Add it to the catalog and deploy (`docs/monitoring.md`, "Add a service") |
| Change a dashboard | Edit `scripts/build-grafana-dashboards.py`, run it, deploy |
| Run a query | `ssh monitoring-01 "curl -s localhost:9090/api/v1/query --data-urlencode 'query=<promql>'"` |

## Useful queries
```promql
homelab:target_state == 0                                  # everything expected up that is down
homelab:pair_state{pair="dns"}                             # 2 up, 1 degraded, 0 down
1 - avg by (vm) (rate(node_cpu_seconds_total{mode="idle"}[5m]))   # CPU per guest
sum by (container_label_com_docker_compose_project) (container_memory_working_set_bytes)  # memory per stack
```

## Gotchas found here
- Prometheus and the exporters listen on 127.0.0.1. Query them over SSH on monitoring-01; Grafana is the only LAN entry.
- Grafana's admin password is applied only on its first start. To change it later use `grafana cli admin reset-admin-password` inside the container, then update `private.yml`.
- Live Compose project names can differ from the repository templates (on coreservices: `services` and `immich`). The catalog's `stack` must use the live name.
- A target label called `name` would overwrite cAdvisor's container name. The exporter jobs label targets `machine` instead.
- The Proxmox and PBS exporters stay off until their read-only tokens are filled in; the hypervisor panels show "No data" until then.
