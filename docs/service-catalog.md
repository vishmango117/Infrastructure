# Service Catalog

| Service | Purpose | Host / runtime | URL / port | Data location | Dependencies | Backup | Owner |
|---|---|---|---|---|---|---|---|
| TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD |
| Hermes Agent | Always-on agent | `ai-sandbox-02` guest; Docker Compose `nousresearch/hermes-agent` | `http://<guest>:9119` (LAN-only, basic auth) | `/srv/services/hermes/data` | Docker; model provider API | `/srv/services/hermes/data` backup | `ai-sandbox-02`
| Rakazo | Self-hosted agent teammates (test) | `ai-sandbox-03` guest; Docker Compose project `rakazo` from `ghcr.io/elie222/rakazo` images | `https://<guest>.<tailnet>.ts.net` and `http://<guest-lan-address>:5173` (LAN and tailnet only; allowlisted sign-up) | Docker volumes of the `rakazo` project; `/srv/services/rakazo/.env` | Docker 26+; Tailscale; a model provider set in the web interface | Archive the volumes and `private.yml` before an upgrade | `ai-sandbox-03` owner |
| Grafana and Prometheus | Dashboards, metrics and health checks for every node, guest and service | `monitoring-01` guest; Docker Compose project `observability` (Prometheus, blackbox, Proxmox and PBS exporters, Grafana) on host networking | `http://grafana.<domain>:3000` (login); Prometheus on 127.0.0.1:9090 | Docker volumes `prometheus-data` (30 days) and `grafana-data`; config and dashboards come from the repository | node_exporter and cAdvisor on every guest; read-only Proxmox and PBS tokens | Not backed up: metrics are rebuilt by scraping, config is in Git | Owner |
| AdGuard Home | DNS resolver and ad blocking | `dns` guests; Docker Compose `adguard/adguardhome:vX.Y.Z` | DNS port 53; admin page over Traefik TLS | `/srv/services/routing_dns/adguard/confdir`; records in the gitignored `group_vars/dns/records.yml` | Docker; Traefik; upstream resolvers; Tailscale (Split DNS) | `/srv/services/routing_dns/adguard/confdir` backup | `dns`

For each service, document deployment method, authentication, update procedure, health checks, logs, and rollback steps.
