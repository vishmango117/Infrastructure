# Network Architecture

## Network and VLAN inventory
| Name | VLAN ID | CIDR | Gateway | DHCP/DNS | Trust level / purpose |
|---|---:|---|---|---|---|
| Management | TBD | TBD | TBD | TBD | Admin access |

## Network flows
Document required source, destination, protocol, port, and business reason for each permitted flow.

## DNS, DHCP, and remote access
- DNS provider/resolvers: two AdGuard Home guests (the `dns` Role), one per node. The router hands both LAN addresses to clients; the tailnet's Split DNS points the internal domain at the resolvers' Tailscale addresses (manual admin-console setting).
- Caller-aware answers: LAN callers receive the LAN address; tailnet callers (`100.64.0.0/10`) receive the Tailscale address for records that have one. `.ts.` names always answer the Tailscale address. Planned records never resolve. Source: `ansible/inventory/group_vars/dns/records.yml` (gitignored masterlist).
- DHCP service: the ISP router. Reservations unchanged since the Pi-hole cutover.
- Remote administration path: SSH from the Mac, LAN address first, tailnet fallback. Deploys run from the controller guest.
- VPN / access control: Tailscale. Off the home LAN, the controller is reached over the tailnet by the Mac's own Tailscale client (`ssh ts-azuredragon`). The on-demand Tailscale container (ephemeral node, loopback SOCKS proxy, single-use one-hour key) is a separate tailnet that reaches only the Proxmox host.

Use real values only where appropriate; do not publish sensitive public endpoints in a public repository.
