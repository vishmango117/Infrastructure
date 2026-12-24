# Ansible

Terraform creates a guest; Ansible configures what runs inside it. Both are needed to rebuild a Standard VM. Appliance guests (firewall, Windows) are not configured by Ansible; their configuration is exported and restored instead.

## Layers

| Layer | What it does | Roles |
|---|---|---|
| Baseline | Updates, packages, admin user and keys, key-only SSH, host firewall, fail2ban, unattended upgrades | `baseline` |
| Installation | The runtime a Role needs | `docker`, `media_mounts`, `dns_host`, `k3s_server`, `k3s_agent`, `dsh_stack` |
| Services | Compose projects deployed from templates in this repository | `compose_services` |

Order for one guest: Terraform Stack, then inventory generation, then the playbook, then data restore. Ansible does **not** restore data (databases, photo libraries, DNS records); that comes from the NAS and the services' own exports.

## Role to playbook map

| Role | Baseline | Installation | Services |
|---|---|---|---|
| coreservices | yes | docker, media_mounts | routing, coreservices (Jellyfin, books; Plex retired), photo, monitoring |
| cs-test (throwaway copy of coreservices) | yes | docker, media_mounts | same projects; group `cs_test`, not a Live VM, so real runs need no `live_apply` |
| gameservices | yes | docker | games, routing_cloudflare |
| dns | yes | docker, dns_host | routing_dns (AdGuard Home and reverse proxy), adguard_dns |
| remote-access | yes | docker | rustdesk |
| finance | yes | docker | none yet (deployed from its own repository) |
| k3s-main | yes | k3s_server, k3s_agent | none (workloads are out of scope) |
| ai-sandbox-01 (DSH stack + Hermes Agent) | yes | dsh_stack (Hermes: native install, no Docker role) | `dsh_stack` on rootful Podman (see `docs/dsh-stack.md`); `hermes_agent` (tag `hermes`, hostname-scoped to `ai_sandbox_01` in `site.yml`) runs Hermes natively as the `hermes` account |
| controller, data-platform, dev-sandbox, ai-sandbox | yes | not described yet | not described yet |
| ai-sandbox-03 (Rakazo) | yes | docker, tailscale | rakazo (hostname-scoped in `site.yml`; shares the `ai_sandbox` group; see `docs/rakazo.md`) |
| pbs (Proxmox Backup Server, Debian 13) | yes | pbs | none |
| monitoring (`monitoring-01`) | yes | docker | observability (Prometheus, blackbox, Proxmox and PBS exporters, Grafana; see `docs/monitoring.md`); not a Live VM |
| firewall, windows-desktop | no (appliance) | no | no |

Every Standard VM also gets **node_exporter** from Baseline, and every Docker host gets **cAdvisor** from the docker role (ai-sandbox-01, whose Docker the docker role does not manage, gets it from its own play in `site.yml`). Both are open only to the monitoring guest. See "Monitoring exporters" below.

`playbooks/site.yml` applies all of it; `playbooks/baseline.yml` and `playbooks/k3s.yml` run one layer.

## Files and what stays private

Real values never go in the repository. Each private file has a committed `.example`.

| File | Holds |
|---|---|
| `ansible/inventory/hosts.yml` | Generated inventory (addresses, VM IDs) |
| `ansible/inventory/addresses.yml` | Addresses Terraform cannot know (guests with no cloud-init address and no guest agent) |
| `ansible/inventory/connection.yml` | Per-group SSH user and key |
| `~/.ssh/HomeServer/` (operator machine, outside the repository) | One SSH key pair per Role. The controller holds copies in its own `~/.ssh/HomeServer/`. See "Create a new VM" in `docs/homelab-vm-shapes.md` |
| `ansible/inventory/group_vars/all/private.yml` | Admin public keys, k3s join token and networks, internal domain, per-project `.env` values, NAS credentials |
| `ansible/inventory/group_vars/dns/private.yml` | AdGuard admin values and upstream resolvers |
| `ansible/inventory/group_vars/dns/records.yml` | The DNS masterlist: deployed and planned records, and the LAN ranges that count as LAN callers |
| `ansible/inventory/group_vars/monitoring/private.yml` | Grafana admin password, the Proxmox exporter token (`PVEAuditor`) and the PBS exporter token (`Datastore.Audit`) |

`group_vars/all/private.yml` also holds `monitoring_source_address`, the one address the exporters answer.

Generate the inventory with `python3 ansible/inventory/generate.py` after any Stack change. It reads each Stack's Terraform state. Every host carries `vm_category: core` or `auxiliary`; core is production infrastructure, auxiliary is expedient and may be off.

## Running it safely

Ansible lives in a virtualenv outside the repository (`python3 -m venv ~/venvs/ansible`, then `pip install ansible-core ansible-lint` and `ansible-galaxy collection install -r ansible/requirements.yml`).

- **Live VMs** (every Role except k3s-main and cs-test) are only run in check mode: `ansible-playbook playbooks/site.yml --check --diff --limit <host>`. A real run is refused unless `-e live_apply=true` is passed after owner approval.
- Work **one VM at a time**, **on a throwaway copy first**, and **never reset the host firewall**.
- When check mode shows a difference from a Live VM, correct the role so it describes the guest. Do not change the guest.
- New or rebuilt guests are the exception: run the playbook for real, then run it again and expect zero changed tasks.
- The Live VM guard play is tagged `always`, so a run limited with `--tags` is still refused on a Live VM without `-e live_apply=true`.

## Monitoring exporters

| Variable | Role | Default | Meaning |
|---|---|---|---|
| `baseline_node_exporter_enabled` | baseline | `true` | Install `prometheus-node-exporter` (Ubuntu or Debian package) with the systemd collector |
| `baseline_node_exporter_port` | baseline | `9100` | Listen port; `ufw` allows it from `monitoring_source_address` only (comment `node-exporter`) |
| `docker_cadvisor_enabled` | docker | `true` | Run the `cadvisor-exporter` container (host networking, so `ufw` filters it) |
| `docker_cadvisor_port` | docker | `9338` | Listen port; `ufw` allows it from `monitoring_source_address` only (comment `cadvisor`). 8080 is taken on two hosts |
| `docker_cadvisor_image` | docker | pinned tag | cAdvisor image |
| `monitoring_source_address` | all (private) | none | The monitoring guest's address. Both roles refuse to open a port without it |

The tasks carry the tags `node_exporter` and `cadvisor`, so they can be rolled out on their own without the Baseline `apt upgrade` or any other task:

```bash
ansible-playbook playbooks/site.yml --tags node_exporter,cadvisor --limit <group> --check --diff
ansible-playbook playbooks/site.yml --tags node_exporter,cadvisor --limit <group> -e live_apply=true
```

Opt a host out with `baseline_node_exporter_enabled: false` or `docker_cadvisor_enabled: false` in its `host_vars`.

To create only the admin user on the existing Standard VMs (every group except the NAS), run the approved admin subset:

```bash
ansible-playbook playbooks/baseline.yml --tags admin --limit standard_vms --ask-become-pass
```

It creates `administrator` with the keys from `group_vars/all/private.yml`, key-only SSH and passwordless sudo. This is the one approved real-run exception before a full Baseline run.

For a Live VM with no `administrator` yet, run the subset from the controller as the personal account, with a role key pinned in `host_vars/<host>.yml` (as for the bastion):

```bash
ansible-playbook playbooks/baseline.yml --tags admin --limit <host> -e ansible_user=<personal-user> -e ansible_ssh_private_key_file=<personal-key> -e ansible_become_exe=sudo.ws -e live_apply=true --ask-become-pass --diff
```

- **Ubuntu 26.04 ships `sudo-rs`.** It wraps Ansible's custom prompt, so a run that asks for a sudo password fails with "Timeout (12s) waiting for privilege escalation prompt". The classic sudo is installed beside it as `sudo.ws`: pass `-e ansible_become_exe=sudo.ws`. Once `administrator` has passwordless sudo, no prompt appears and the flag is not needed.
- **Check mode cannot preview the first run.** It fails at "Admin user keeps its authorized keys" ("user must exist") because the account does not exist yet. Run the real subset, then re-run: the second run reports `changed=0`.
- The subset creates the account and keys only. The key-only SSH hardening (`PasswordAuthentication no`) comes with the full Baseline run, which should go through `--check --diff` first.

## How the roles were verified

A copy of a Live VM cannot safely be booted on the LAN: it carries the same static address, hostname and VPN identity as the original. The roles were therefore tested the way a real rebuild runs, on a **disposable VM** made by Terraform from the Golden image (passwordless admin user, nothing to lose), then destroyed:

| Role | Result |
|---|---|
| baseline | First run applies, second run changes nothing; key login works, password login refused, firewall and fail2ban active |
| docker | Docker Engine and Compose from Docker's repository on Ubuntu 26.04; admin user in the `docker` group |
| compose_services | Remote-access, monitoring and resolver projects deployed and running; all eight compose templates validate with `docker compose config`; images, ports and container names match the live snapshots (exceptions below) |
| dns_host | Resolver stub released and port 53 owned by the container; the host still resolves names; AdGuard Home healthy and answering |
| media_mounts | Share mounted through systemd automount against a stand-in SMB server; credentials file mode 600; re-runs change nothing |
| k3s_server, k3s_agent | Three nodes Ready, cross-node pod DNS works, re-runs change nothing |

Bugs found this way and fixed: a resolver restart that never fired after a failed run, `resolv.conf` left pointing at the stub, the media group id colliding with a system group, a mount point that reported a change every run, and a missing published port on the resolver.

## Not yet checked against the Live VMs

Check-mode runs against the real guests are still to do, and are blocked by:

- The Live VMs use personal accounts whose `sudo` needs a password, which Ansible does not have. Options: an admin user with key-only sudo (what Baseline creates), or a sudo password supplied at run time.
- Two guests present changed SSH host keys (one was rebuilt). Verify the new keys through the Proxmox console, then update `known_hosts`.
- The finance guest was rebuilt from the Golden image. It uses `administrator` and the key `~/.ssh/HomeServer/finance`.

## Known differences from the Live VMs

The roles describe what runs today, with these deliberate differences. Expect them to show in the first check-mode run:

- Compose projects live in `/srv/services/<project>/compose.yml`; the Live VMs keep several compose files in one home directory.
- Media shares are mounted under `/mnt/media/<share>` with systemd automount; the Live VM mounts them under a user's home directory. The shared media group has gid 1001 on the live coreservices guest.
- Plex is retired and not described; Jellyfin replaces it (its container runs as uid 1000).
- Jellyfin's duplicate mount entries are collapsed to the effective set, and cAdvisor's stray line-continuation characters are dropped.
- Prometheus and Redis are not described, because they are not running today.
- Docker comes from Docker's own apt repository (it publishes Ubuntu 26.04). If that ever stops, set `docker_package_source: ubuntu`.
- The resolver's Traefik dashboard port (8082) is published by the compose file but not opened in the host firewall rules.

## Test guest on the second node

`cs-test` is built from the Golden image on the second node and configured with the same roles. Run only limited plays: never the whole `site.yml` against production hosts. Needs `media_mounts_username`/`media_mounts_password` for the NAS shares; until then the share directories stay empty and Jellyfin shows no library. The `compose_services_data_dirs` variable pre-creates bind-mount directories owned by the admin user: without it Docker creates `jellyfin/config` as root and the container, which runs as uid 1000, crashes with `Access to the path '/config/log' is denied`. Verified 2026-11-01: baseline and compose plays are idempotent, Jellyfin answers on port 8096.

## Gaps to close

These could not be captured from the snapshots and need a read-only look at the Live VMs:

1. Traefik's static config, dynamic config and `acme.json` for the coreservices, gameservices and dns hosts. Without them the Traefik containers restart in a loop.
2. Prometheus and Grafana provisioning files.
3. The resolver's CNAME files (data to back up, not to template). IP records now live in `dns_custom_records`.
4. What the controller, data-platform and dev-sandbox guests run, so their Installation and services can be described.

## Security notes found while preparing this

- One Live VM's Traefik compose file embeds an API token in plain text. The template reads it from a gitignored env file instead. Rotate that token and move the live file to an env file.
- Grafana is configured with anonymous Admin access and no login form. That is acceptable only on a trusted internal network.

## Rebuilding one Standard VM

1. Apply the Role's Terraform Stack.
2. `python3 ansible/inventory/generate.py`.
3. `ansible-playbook playbooks/site.yml --limit <host>` (add `--check --diff` for a Live VM).
4. Restore the Role's data from the NAS or the service's own export.
