# Proposal

## Why

The `dns` Role still runs Pi-hole on two imported, older-shape VMs. The owner chose AdGuard Home as the replacement: it serves DNS and blocks ads from one container, and it keeps its settings in one YAML file. The custom records today live inside Pi-hole's own database, so no managed file holds the record list and every edit needs its web page. This change makes one records file the source of truth, deploys it to a fresh micro pair, and keeps a copy in the Obsidian vault.

## What Changes

- Rebuild the `dns` Stack as two micro cloud-init VMs (`dns-01` on `pve`, `dns-02` on the second node), cloned from the Golden image through `modules/vm-cloudinit` with the `small` Profile (1 core, 2048 MB, 16 GB). **BREAKING**: the same apply destroys the old Pi-hole pair, so DNS has a short outage while the new pair boots.
- The new pair takes over the old pair's static LAN addresses and MAC addresses, so the router, DHCP and clients need no change.
- Replace the Pi-hole service in the `routing_dns` Compose project with the `adguard/adguardhome` image. The Traefik reverse proxy and its certificates stay as they are.
- Add an `adguard_dns` Ansible role that seeds the AdGuard configuration once, then adds or removes the custom records on both resolvers through the AdGuard API. One edit in the gitignored records file, plus one playbook run, applies a record to both guests without a restart.
- Retire Pi-hole: the apply removes both old VMs, and the old custom records move into the records file before the cutover.
- Extend `scripts/obsidian-export.py` to write the records file as a private generated vault note, `Deployed/DNS-Records.md`, next to `VM-List` and `Current-Deployment`.

## Capabilities

### New Capabilities
- `homelab/adguard-dns-vm`: the DNS Role as a micro VM pair — one cloud-init guest per node running AdGuard Home, one gitignored records file as the source of truth for custom records on both resolvers, the Pi-hole pair retired after cutover, and a private vault copy of the records.

### Modified Capabilities
None. `openspec/specs/` is still empty; this change adds its first capability under `homelab/`.

## Impact

- Terraform: `terraform/homelab/stacks/dns/` changes from `vm-legacy` (imported pair) to `vm-cloudinit` (two micro guests, one per node). The plan destroys two and creates two.
- Ansible: a new role `ansible/roles/adguard_dns/`; a new play in `site.yml` after `compose_services`; the `routing_dns.yml.j2` template swaps Pi-hole for AdGuard Home; the `dns` group gains AdGuard variables and a `dns_custom_records` list in its gitignored private vars, with a committed `.example`.
- Secrets, all gitignored: AdGuard admin user, password and password hash; upstream resolvers; the records file with live LAN and Tailscale addresses.
- Runtime: image `adguard/adguardhome` with a pinned tag; data under the Compose project directory (`./adguard/confdir`); ports 53 and the Traefik-fronted admin page stay as the group's firewall rules already allow.
- Docs and vault: `docs/ansible.md`, `docs/proxmox-inventory.md`, `docs/recovery-runbook.md`, `docs/service-catalog.md`, a new `docs/adguard-dns.md` runbook, a new `docs/guides/Guide-AdGuard-Home.md`, `Guide-Home-Services` rows, `scripts/obsidian-export.py`, and the private-notes rules text in `README.md` and `openspec/config.yaml`.

## Out of scope

1. Split-view DNS with one name for both networks. The owner chose two names: `host.<domain>` for the LAN and `host.ts.<domain>` for Tailscale.
2. Tailscale on the DNS guests themselves; the records only point at other hosts' Tailscale addresses.
3. Public exposure of the admin page beyond the existing Traefik TLS.
4. Migrating Pi-hole statistics, query logs or filter lists; only the custom records and upstream resolvers carry over.
5. New Terraform modules or Profiles; the `small` Profile already fits a micro DNS guest.
