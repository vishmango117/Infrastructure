# AdGuard DNS runbook

## What runs

The `dns` Role is two micro cloud-init guests, one on `pve` and one on the second node. Each guest runs AdGuard Home in the `routing_dns` Compose project, behind Traefik. AdGuard Home answers DNS on port 53. Its admin page runs in the container on port 80 and Traefik serves it over HTTPS.

The two guests keep the LAN addresses and MACs of the old Pi-hole pair. DHCP and client settings do not change.

## Record file

`ansible/inventory/group_vars/dns/private.yml` holds `dns_custom_records`. Each entry has `host`, `lan_ip` and an optional `ts_ip`. The role applies `<host>.<domain>` for the LAN address and `<host>.ts.<domain>` for a Tailscale address.

The record file is the only source. A rewrite added only in the admin page is removed at the next playbook run.

## Change a record

1. Edit `dns_custom_records` in the gitignored `ansible/inventory/group_vars/dns/private.yml`.
2. Run `python3 ansible/inventory/generate.py` if a guest changed.
3. Run the AdGuard play for the `dns` hosts from the controller.
4. Check both resolver addresses answer the new LAN name and its `.ts.` name.
5. Run the vault export so `Deployed/DNS-Records.md` matches the file.

## Rebuild or rollback

1. Apply the `terraform/homelab/stacks/dns` Stack. The plan destroys the two old guests and creates the two micro guests.
2. Run the inventory generator.
3. Run `site.yml --limit dns` from the controller.
4. Restore `adguard/confdir`, the records file and the Traefik config files from backup.
5. If the new pair fails, restore the old Pi-hole guests from the NAS VM backups, per `docs/recovery-runbook.md`.

DNS is down while the new pair clones and boots. Run the apply at a quiet time.

## Checks

- `dig <guest>.<domain>` returns the expected LAN address on both resolver addresses.
- `curl` to the admin page through Traefik asks for a login.
- A domain on AdGuard's default block lists returns a blocked answer.
- A second playbook run makes no persistent change and restarts no container; temporary render files are rewritten.
