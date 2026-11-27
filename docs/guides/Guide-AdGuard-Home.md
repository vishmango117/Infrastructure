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

`ansible/inventory/group_vars/dns/private.yml` holds `dns_custom_records`. The role lists rewrites through `/control/rewrite/list`, adds missing ones through `/control/rewrite/add` and deletes stale ones through `/control/rewrite/delete`.

The file wins. A rewrite made only in the admin page is deleted at the next playbook run. A record change does not restart the container.

## Checks

- Both resolver addresses answer on port 53.
- The admin page asks for a login.
- A default block-list domain is blocked.
- An unchanged second run makes no persistent change; temporary render files are rewritten.

See [[adguard-dns]] for the runbook and [[recovery-runbook]] for restore.
