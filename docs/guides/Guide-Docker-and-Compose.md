---
tags: [guide, docker, compose]
---
# Docker and Docker Compose

## What they are
Docker runs applications in containers. Compose starts several containers from one `compose.yml` file.

## How it is used here
- The `docker` role installs Docker Engine and the Compose plugin.
- The `compose_services` role writes each project to `/srv/services/<project>/` and starts it.
- Projects share an external Docker network named `proxy`.
- All services run as the `administrator` account.
- Every Docker host also runs **cAdvisor** (`cadvisor-exporter`, port 9338, host networking) for the monitoring guest. It reads per-container CPU, memory, network and restarts, and keeps the Compose project and service labels so dashboards can group containers by stack. See `docs/monitoring.md`.

## Everyday commands (on a guest)
```sh
cd /srv/services/<project>
sudo docker compose ps
sudo docker compose logs --tail 100 -f <service>
sudo docker compose up -d                 # create or update
sudo docker compose restart <service>
sudo docker compose pull && sudo docker compose up -d   # upgrade images
sudo docker exec -it <container> sh       # shell inside
```

## Deploy a project through Ansible
1. Add the project name to `compose_services_projects` in the group's `group_vars` file.
2. Make sure a template exists: `ansible/roles/compose_services/templates/projects/<name>.yml.j2`.
3. Put environment values in `private.yml` under `compose_services_env`.
4. Open its ports in `baseline_ufw_rules` in the same group file.
5. Run the playbook for that guest.

## Reverse proxy: every service guest gets Traefik

A guest that runs services puts them behind Traefik instead of publishing their ports to the LAN. One name, `<label>.<domain>`, one certificate, one place to firewall (80 and 443).

1. Add `traefik` to the guest's `compose_services_projects`, and `compose_services_env.traefik.CF_DNS_API_TOKEN: "{{ cloudflare_dns_api_token }}"` (the shared token is in the gitignored `group_vars/all/private.yml`, with `compose_services_acme_email`).
2. Set `compose_services_host_label` (no underscores: a certificate name cannot carry one).
3. List each service in `compose_services_routes`:
   - web: `{name: grafana, hosts: [monitoring, grafana], backend: "http://127.0.0.1:3000"}`. Bind the service to `127.0.0.1` so Traefik is the only way in.
   - plain TCP or any other IP service: `{name: gitssh, protocol: tcp, listen: 2222, backend: "127.0.0.1:22"}`. It gets its own entry point, so open that port in `baseline_ufw_rules`.
4. Open 80 and 443 in `baseline_ufw_rules` for the LAN and `100.64.0.0/10`; add a `tcp` probe on 443 to the service catalog.

The role writes the static config and the routes (Traefik reloads routes without a restart) and warns during a run when a guest has Compose projects but no reverse proxy. A guest that must not have one sets `compose_services_proxy_exempt: true` with the reason next to it.

Certificates are a Let's Encrypt wildcard for the home domain by Cloudflare DNS challenge (apex plus `*.<domain>`); nothing is published. For a new guest, deploy once with `-e traefik_acme_staging=true` to prove the challenge without using the production limit (five identical certificates a week), then empty `config/acme.json` (`sudo truncate -s 0`) and redeploy without the flag. Traefik reads no Docker socket here: routes are files, so the proxy cannot control Docker. `acme.json` belongs to root because the container drops every capability and so cannot read another user's 0600 file.

## Gotchas found here
- A host port needs a ufw rule (Hermes no longer uses Docker; it runs natively on `ai-sandbox-01`).
- Pin image tags. `latest` changes on every pull.
- A published container port (`ports:`) bypasses `ufw`: Docker writes its own iptables rules. That is why cAdvisor uses host networking, so `ufw` can limit it to the monitoring guest.
- Do not edit a deployed `compose.yml` by hand. Ansible overwrites it.
- Old hand-built compose files live in `CoreServices/` and `Containarr/`. They are not managed by Ansible.
