---
tags: [guide, docker, compose]
---
# Docker and Docker Compose

## What they are
Docker runs applications in containers. Compose starts several containers from one `compose.yml` file.

## How it is used here
- The `docker` role installs Docker Engine and the Compose plugin.
- The `compose_services` role writes each project to `/srv/services/<project>/` and starts it.
- Hermes is the exception. Its own role writes `/srv/services/hermes/compose.yml` and uses the `community.docker.docker_compose_v2` module.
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

## Gotchas found here
- A host port needs a ufw rule. Hermes port 9119 works with a plain `ufw allow` rule limited to the LAN.
- Pin image tags. `latest` changes on every pull.
- A published container port (`ports:`) bypasses `ufw`: Docker writes its own iptables rules. That is why cAdvisor uses host networking, so `ufw` can limit it to the monitoring guest.
- Do not edit a deployed `compose.yml` by hand. Ansible overwrites it.
- Old hand-built compose files live in `CoreServices/` and `Containarr/`. They are not managed by Ansible.
