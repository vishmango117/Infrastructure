---
tags: [guide, services, traefik, adguard, media]
---
# Home services

All of these run as Docker Compose projects. See [[Guide-Docker-and-Compose]].

## Services by guest
| Guest (Role) | Compose project | What runs |
|---|---|---|
| coreservices | `routing` | Traefik reverse proxy |
| coreservices | `coreservices` | Jellyfin (media), Calibre-Web (books) |
| coreservices | `photo` | Immich (photos) with Postgres, Valkey, machine learning |
| monitoring-01 | `observability` | Prometheus, blackbox_exporter, Proxmox and PBS exporters, Grafana (see `docs/monitoring.md`) |
| dns (two guests) | `routing_dns` | AdGuard Home resolver and Traefik |
| keycloak-01 | `keycloak`, `traefik` | Central Keycloak (identity server, realms, Postgres 16); Traefik is the only way in |
| gameservices | `games` | Minecraft server, Satisfactory server |
| gameservices | `routing_cloudflare` | Traefik with Cloudflare DNS |
| remote-access | `rustdesk` | RustDesk server (remote desktop relay) |
| finance | none | The application deploys from its own repository |
| cs-test | same as coreservices | Throwaway copy |

Every Docker host also runs a cAdvisor container (`cadvisor-exporter`) and every guest node_exporter for the monitoring guest. The live Compose project names on coreservices are `services` (Jellyfin, Calibre-Web, Plex, Traefik, the Portainer agent) and `immich`, which differ from the repository's project names. The old Grafana and cAdvisor there were retired when monitoring-01 took over.

Plex was retired. `Containarr/` holds a separate arr stack with its own Traefik. `CoreServices/` holds the older hand-built compose files.

## What each piece does
- **Traefik** receives web traffic on ports 80 and 443 and routes it to the right container by host name.
- **AdGuard Home** answers DNS for the LAN and blocks ad domains. DNS uses port 53. Its admin page is behind Traefik.
- **DNS records** live in the masterlist `ansible/inventory/group_vars/dns/records.yml` (deployed and planned lists); see [[adguard-dns]]. LAN callers receive the LAN address; tailnet callers receive the Tailscale address for records that have one.
- **Cloudflare** is used for DNS challenges. The API token is in `private.yml` under `compose_services_env`.
- **Jellyfin** plays media from the NAS mounts.
- **Immich** stores and shows photos.
- **RustDesk** relays remote desktop sessions. Its key pair is created on first start. Re-issue it to clients after a rebuild.

## Ports opened by Ansible
The `baseline_ufw_rules` list in each group's `group_vars` file. Example: `coreservices` opens 80, 443, 2283 (Immich), 8096 and 8920 (Jellyfin), 8090 (books).

## Gotchas
- Restore data after a rebuild: Ansible does not restore data. See [[recovery-runbook]].
- Rotate any token that was ever stored in plain text in a compose file.
- A public hostname needs DNS and a Cloudflare setting that this repository does not create.

See [[service-catalog]] and [[ansible]].
