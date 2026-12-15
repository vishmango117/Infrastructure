# Proposal

## Why

The `dns` Role still ran Pi-hole on two imported, older-shape VMs; the owner chose AdGuard Home as the replacement, and the rebuilt micro pair is now deployed. Two gaps remain. The custom records sit inside the AdGuard credentials file with no list of names that are planned but not yet live, and no single place to add or remove entries. And every name answers only on the LAN: away from home nothing resolves, and the owner wants one internal domain that answers the LAN address to LAN clients and the Tailscale address to tailnet clients, with a readable vault copy of both deployed and planned records.

## What Changes

- Rebuilt pair (done): the `dns` Stack is two micro cloud-init VMs (`dns-01` on `pve`, `dns-02` on the second node), cloned from the Golden image with the `small` Profile, taking over the old Pi-hole pair's static LAN and MAC addresses.
- AdGuard Home runs inside the existing `routing_dns` Compose project behind the unchanged Traefik; the Pi-hole pair was destroyed by the same apply, after its records and upstream resolvers were captured.
- **The records move into a dedicated gitignored masterlist**, `ansible/inventory/group_vars/dns/records.yml`, with two lists: `dns_custom_records` (deployed) and `dns_planned_records` (planned or stopped), plus a committed `.example`. Adding or removing an entry, or promoting a planned entry, is one edit plus one playbook run; both resolvers converge without a restart.
- **One shared name per host, answered by caller network:** `<host>.<domain>` answers the LAN address to LAN clients and the Tailscale address to tailnet clients (`100.64.0.0/10`) through client-scoped AdGuard rules; `<host>.ts.<domain>` keeps answering the Tailscale address everywhere; entries without a Tailscale address answer the LAN address to everyone. This supersedes the two-name-only decision recorded earlier in this change.
- **The resolvers join the tailnet:** the existing `tailscale` role runs on `dns_01` and `dns_02` with MagicDNS acceptance off, and `Rocinante-MediaServices` re-joins to replace its stale tailnet entry. The tailnet's Split DNS for `<domain>` points at the two resolvers' Tailscale addresses (one manual admin-console step).
- **Guests that publish tailnet-addressed services allow the tailnet range** on those ports; first the DSH SSO and Keycloak ports on `ai-sandbox-01`.
- **The vault note becomes the readable copy:** `scripts/obsidian-export.py` writes `Deployed/DNS-Records.md` with a Deployed table and a Planned table, both generated from the masterlist.
- **Deploys run from the controller, reached over the tailnet when away:** the playbook keeps running on `AzureDragon-Ansible`, which holds the per-Role keys; off the home LAN, the operator reaches the controller through the on-demand Tailscale container (an ephemeral node with a loopback SOCKS proxy and a single-use auth key), so no deploy needs the home LAN.
- The operator-side automation (the Tailscale client's disconnect-on-home-Wi-Fi setting) is documented in the guides, not managed by the repository.

## Capabilities

### New Capabilities
- `homelab/adguard-dns-vm`: the DNS Role as a micro VM pair — one cloud-init guest per node running AdGuard Home, one gitignored masterlist of deployed and planned records as the source of truth, client-aware answers that map one shared name to LAN or Tailscale addresses by caller network, the resolvers on the tailnet with Split DNS, the Pi-hole pair retired, and a private vault copy of both record lists.

### Modified Capabilities
None. `openspec/specs/` is still empty; this change adds its first capability under `homelab/`.

## Impact

- Terraform: `terraform/homelab/stacks/dns/` changed from `vm-legacy` (imported pair) to `vm-cloudinit` (two micro guests, one per node). Applied; the Stack now plans clean.
- Ansible: the `adguard_dns` role reconciles global rewrites and client-scoped rules; `site.yml` extends the `tailscale` play to `dns` and the `coreservices` host; `group_vars/dns/records.yml` (gitignored, with a committed example) replaces the records list in `private.yml`; `group_vars/ai_sandbox` gains tailnet-range firewall rules for the DSH ports.
- Secrets, all gitignored: the AdGuard admin values stay in `group_vars/dns/private.yml`; the masterlist holds live LAN and Tailscale addresses; the Tailscale auth key stays in `group_vars/all/private.yml`.
- Runtime: unchanged images, ports and Traefik rules; the shared names keep matching the existing `Host()` rules and the existing wildcard certificate. Split DNS is a manual Tailscale admin-console setting, verified by task.
- Docs and vault: `docs/adguard-dns.md`, `docs/ansible.md`, `docs/network-architecture.md`, `docs/guides/Guide-AdGuard-Home.md`, `Guide-Model-Gateway-and-Tailscale.md`, `Guide-Home-Services` rows, `scripts/obsidian-export.py`, the private-notes rules text, the vault's hand-written `Network-and-Access.md` and `Known-Issues.md` (the stale Rocinante tailnet entry is dropped once re-joined), and the vault's architecture diagram (`build_drawio.py`, `Homelab-Infrastructure.drawio` + PNG, `Homelab-Diagram.md`).

## Out of scope

1. Subnet routing of the home LAN into the tailnet (the rejected alternative). Revisit only if LAN-only hosts must be reachable away from home.
2. Tailscale on LAN-only guests (`nas`, `pbs-01`, `meridian`, the k3s guests): their shared names answer the LAN address everywhere; joining them is a later change.
3. Public exposure of the admin page beyond the existing Traefik TLS.
4. Migrating Pi-hole statistics, query logs or filter lists; only the custom records and upstream resolvers carried over.
5. New Terraform modules or Profiles; the `small` Profile already fits a micro DNS guest.
6. Managing the operator's Tailscale client automation from the repository; the guides document the On-Demand Wi-Fi setting only.
