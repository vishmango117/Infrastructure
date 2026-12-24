---
tags: [guide, adguard, dns]
---
# AdGuard Home

AdGuard Home is one DNS service. It answers DNS queries, blocks ad domains and keeps its settings in `AdGuardHome.yaml`.

## Where it runs

Two micro cloud-init guests in the `dns` Role, one on each node. Each runs the `adguard/adguardhome` image in the `routing_dns` Compose project. Traefik serves the admin page over HTTPS.

The admin page listens in the container on port 80. The container publishes DNS on port 53. A loopback port on the guest serves the API for Ansible.

## The seed

The `adguard_dns` role writes `AdGuardHome.yaml` once, with:
- the admin user and a bcrypt password hash;
- the upstream resolvers;
- an empty rewrite list.

AdGuard Home rewrites this file after the first start, so the role does not force it again. A restart happens once when the seed lands.

## The records

`ansible/inventory/group_vars/dns/records.yml` (gitignored; shape in the committed `records.example.yml`) holds the masterlist: `dns_custom_records` (deployed) and `dns_planned_records` (planned, never served). The role reconciles two disjoint surfaces so nothing shadows anything:

- **Global rewrites** (`/control/rewrite`): LAN-only shared names and every `.ts.` name.
- **Client-scoped rules** (`/control/filtering/set_rules`, inside `# BEGIN ANSIBLE MANAGED DNS` / `# END ANSIBLE MANAGED DNS` markers): dual-network shared names. Each range in `adguard_lan_ranges` answers the LAN address; `100.64.0.0/10` answers the Tailscale address. A global rewrite for a dual-network name would shadow these, so the reconcile deletes it on sight.

The file wins. A managed name changed only in the admin page is removed at the next playbook run; manual rules outside the markers survive. A record change does not restart the container.

## Checks

- Both resolver addresses answer on port 53.
- The admin page asks for a login.
- A default block-list domain is blocked.
- From the LAN, a dual-network shared name answers the LAN address; from the tailnet, the Tailscale address. A planned name never answers.
- An unchanged second run makes no persistent change; temporary render files are rewritten.

Set the Tailscale client's On-Demand setting to disconnect on the home Wi-Fi, so a device at home keeps querying the LAN path.

If Tailscale stays connected at home, the device's queries for the home domain go through Split DNS to the resolvers' Tailscale addresses, so dual-network names answer their Tailscale address and LAN-only names still answer the LAN address. Both work. Checked 2026-12-19 from the home LAN with Tailscale connected: the shared names answered Tailscale addresses and Grafana opened through the tailnet with a valid certificate. The only cost is that traffic to those services takes the tailnet path instead of the LAN.

See [[adguard-dns]] for the runbook and [[recovery-runbook]] for restore.
