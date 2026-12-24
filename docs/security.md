# Security

## Access control
- Manage every VM through the Admin user (`administrator`) with its Role's SSH key; no personal accounts on VMs. Least privilege everywhere else.
- Require MFA for administrative and cloud accounts where available.
- Remove or disable unused accounts and services.
- `ai-sandbox-03` runs Rakazo. Its supervisor holds the Docker socket, so a bot escape owns that guest. The guest holds no production data. Bot computers start with restricted egress, and sign-up is limited to an allowlist. See `docs/rakazo.md`.
- `ai-sandbox-01` also runs Hermes Agent natively as a dedicated unprivileged local account `hermes`: no sudo, no `docker`, `podman`, `adm` or `lxd` groups, key-only SSH with the Hermes Role key (`/etc/ssh/sshd_config.d/99-hermes.conf`), and a systemd user slice capped at `MemoryMax=3G` with `CPUWeight=50`. It cannot change DSH, its containers or the firewall.
- `keycloak-01` runs the central Keycloak (`keycloak.md`). Its realm administrators (`realm-admin`) and the `master` administrator must use a second factor; the `master` realm is for administering the server only; the temporary bootstrap administrator is deleted after the first named administrator works. The admin console shares the `sso` name with the realms, so it is reachable from the LAN and from every tagged tailnet device: the second factor, brute-force protection and strong passwords are the protection. Nothing is published to the internet (no public record, no router rule, no Funnel).

## Secrets management
- Never commit credentials, private keys or tokens, even encrypted. Real values live only in gitignored files (`.env`, `*.tfvars`, `inventory/hosts.yml`, `host_vars/*.yml`, `docs/private/`), each with a committed `.example`.
- The pre-commit and commit-msg hooks and CI run gitleaks; run `scripts/scan-text.sh` on issue and comment text before posting.
- Rotate credentials after suspected exposure.
- Keycloak's secrets (`keycloak_db_password`, `keycloak_admin_password`, `keycloak_owner_email`, `keycloak_realm_admin_email`, `keycloak_initial_passwords`) live only in the gitignored `ansible/inventory/group_vars/keycloak/private.yml`. Realm definition files hold settings only: no users, passwords or client secrets. The export script (`scripts/obsidian-export.py`) never writes a Keycloak administrator login and refuses to finish if a value from that private file appears in a generated note.

## Monitoring
- Exporters answer only the monitoring guest: node_exporter (9100) and cAdvisor (9338) are allowed from `monitoring_source_address` by `ufw`, or by an iptables rule installed by the same roles where `ufw` is inactive (the controller and coreservices). Container metrics show container names and Compose project names, so they are not left open to the LAN.
- Prometheus and its exporters on `monitoring-01` listen on 127.0.0.1. Grafana (port 3000) is the only LAN entry, restricted to `monitoring_grafana_allowed_from`, with a login and no anonymous access. The admin password is `grafana_admin_password` in the gitignored `group_vars/monitoring/private.yml`.
- The Proxmox exporter uses a token with the read-only `PVEAuditor` role, the PBS exporter a token with `Audit` only; neither can change anything. Both live in the same gitignored file. Grafana is plain HTTP on the LAN until the Keycloak and TLS follow-up.
- A guest-side `observer` account and the Hermes responder are a later change (`homelab-alerting-responder`).

## Patch management
Record supported versions, update cadence, maintenance windows, and rollback strategy.

## Exposure review
Maintain an inventory of externally reachable services, firewall rules, and the justification for each exposure.
- Rakazo web on `ai-sandbox-03`: published on the LAN address only (Docker-published ports bypass `ufw`) and over tailnet HTTPS with `tailscale serve`. The LAN origin is plain HTTP, for testing. No public path, no Funnel.
- Hermes Agent on `ai-sandbox-01`: no network listener and no new firewall rule. The gateway's only socket is a loopback ephemeral port; Hermes Desktop reaches it through an SSH connection as `hermes` (`Host aisandbox01-hermes`, LAN first then tailnet, ControlMaster). No webapp, Tailscale Serve or public path.
