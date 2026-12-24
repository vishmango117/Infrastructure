# AdGuard DNS runbook

## What runs

The `dns` Role is two micro cloud-init guests, one on `pve` and one on the second node. Each guest runs AdGuard Home in the `routing_dns` Compose project, behind Traefik. AdGuard Home answers DNS on port 53. Its admin page runs in the container on port 80 and Traefik serves it over HTTPS.

The two guests keep the LAN addresses and MACs of the old Pi-hole pair. DHCP and client settings do not change.

Both guests also run Tailscale, so they answer from the LAN and from the tailnet. The tailnet's Split DNS points the internal domain at the resolvers' Tailscale addresses (a manual Tailscale admin-console setting). The resolvers never accept the tailnet's own DNS settings, so no loop exists.

## Record masterlist

`ansible/inventory/group_vars/dns/records.yml` (gitignored; shape in the committed `records.example.yml`) is the one place records are added and removed. Two lists:

- `dns_custom_records`: deployed. Reconciled onto **both** resolvers on every playbook run.
- `dns_planned_records`: planned or stopped. Never served, never resolved — enforced with NXDOMAIN rules, because an upstream (the router's DHCP DNS) can still answer a stopped guest's name. Promote a record by moving it into `dns_custom_records`.

Each entry carries `host`, `target` (free text, shown in the vault note), `lan_ip` and an optional `ts_ip`. A `host: '@'` entry is the bare home domain itself (the Proxmox cluster head): it has no `.ts.` name. The file also holds `adguard_lan_ranges`, the LAN CIDRs that count as LAN callers.

## Caller-aware answers

One shared name per host, answered by the network that asks:

| Query | LAN caller | Tailnet caller (100.64.0.0/10) |
|---|---|---|
| `<host>.<domain>`, entry has `ts_ip` | LAN address | Tailscale address |
| `<host>.<domain>`, entry has no `ts_ip` | LAN address | LAN address |
| `<host>.ts.<domain>` | Tailscale address | Tailscale address |

Inside AdGuard the two surfaces are disjoint: dual-network shared names live as client-scoped `$dnsrewrite` rules in the custom filtering rules, between `# BEGIN ANSIBLE MANAGED DNS` / `# END ANSIBLE MANAGED DNS` markers; LAN-only shared names and `.ts.` names live as ordinary rewrites. A global rewrite for a dual-network name would shadow the scoped answers, so the reconcile deletes it on sight. A caller outside the LAN ranges and outside the tailnet gets no answer for a dual-network name.

The masterlist wins. A rewrite or managed-rule change made only in the admin page is removed at the next run. Manual rules outside the markers survive.

## Change a record

1. Edit `dns_custom_records` in the gitignored `ansible/inventory/group_vars/dns/records.yml` (or move an entry between the two lists to promote or retire it).
2. Run the AdGuard play for the `dns` hosts from the controller.
3. Check both resolver addresses answer the new name as expected: a LAN query returns the LAN address, a tailnet query returns the Tailscale address.
4. Run the vault export so `Deployed/DNS-Records.md` (Deployed and Planned tables) matches the masterlist.

## Deploy from off the home LAN

Ansible runs from the controller (`AzureDragon-Ansible`), which holds the per-Role keys. At home, SSH to it over the LAN. Away from home, use the Mac's own Tailscale client (the main tailnet, the one that holds the controller, the bastion and the guests):

```sh
ssh ts-azuredragon                # the managed ssh alias; or ssh administrator@<controller>.<domain> once Split DNS answers
# run the playbook from the controller as usual
```

The on-demand Tailscale container (`tailscale-b-ondemand`, the vault's `Decision-OnDemand-Tailnet-Access`) is **not** a way to reach the controller. It joins a different tailnet, the one that holds the Proxmox host, so the controller is not one of its peers and Split DNS for the home domain is not set there. Checked 2026-12-19: its peer list held only the Proxmox host and personal devices, a shared name through its `socks5h` proxy failed, and a connection to the controller's Tailscale address only succeeded because the Mac's own Tailscale carried it. Use the container to reach Proxmox. Its key is single-use and valid for one hour, and the ephemeral node is gone from the tailnet when the container stops (checked the same day).

## The `sso` record (central Keycloak)

One shared name, `sso.<home domain>`, points at `keycloak-01` and is the issuer host of every Keycloak realm (`keycloak.md`). It is an ordinary dual-network record: LAN callers get the guest's LAN address, tailnet callers its Tailscale address (`ts_ip`). Add it to `dns_planned_records` first (NXDOMAIN on both resolvers); once `https://sso.<home domain>` answers on the guest through Traefik, move it to `dns_custom_records` and run the AdGuard play one resolver at a time. Never rename it: it is every client's `redirect_uri` and token issuer host. Client hosts and their containers must use these resolvers, or they cannot reach the issuer.

## Rebuild or rollback

1. Apply the `terraform/homelab/stacks/dns` Stack.
2. Run the inventory generator.
3. Run `site.yml --limit dns` from the controller.
4. Restore `adguard/confdir`, the records masterlist and the Traefik config files from backup.
5. If the new pair fails, restore the old Pi-hole guests from the NAS VM backups, per `docs/recovery-runbook.md`.

DNS is down while the new pair clones and boots. Run the apply at a quiet time.

## Checks

- `dig <guest>.<domain>` from the LAN returns the LAN address on both resolver addresses.
- `dig <host>.<domain>` from a tailnet client returns the Tailscale address for dual-network records.
- A planned name never resolves on either resolver.
- `curl` to the admin page through Traefik asks for a login.
- A domain on AdGuard's default block lists returns a blocked answer.
- A second playbook run makes no persistent change and restarts no container; temporary render files are rewritten.
- Set the Tailscale client's On-Demand setting to disconnect on the home Wi-Fi, so LAN queries keep taking the LAN path.
