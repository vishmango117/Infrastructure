---
tags: [guide, start-here]
---
# Start here: if you forgot everything

This repository builds and runs a home server estate. You wrote it. This page is the map.

## What this is
- A **two-node Proxmox cluster** runs about twenty guests (virtual machines).
- **Terraform** creates each guest. **Ansible** configures what runs inside it.
- **OpenSpec** records each change as a proposal, design, specs and tasks.
- **Obsidian** holds the notes that explain it all.
- Real addresses and secrets stay in private files. The repository holds placeholders only.

## Three places where work happens
| Place | What runs there |
|---|---|
| Operator machine (your laptop) | Terraform, the inventory generator, OpenSpec, the Obsidian vault. Terraform state lives only here |
| Controller guest | Ansible. It holds the per-Role SSH keys and a copy of the repository without git |
| Proxmox nodes | The guests |

## The tools
| Tool | Job here | Guide |
|---|---|---|
| Proxmox VE | Runs the guests | [[Guide-Proxmox]] |
| Terraform | Creates guests | [[Guide-Terraform]] |
| cloud-init and the Golden image | First boot identity of a new guest | [[Guide-Cloud-Init-and-Golden-Image]] |
| Ansible | Configures guests | [[Guide-Ansible]] |
| Docker and Compose | Runs most services | [[Guide-Docker-and-Compose]] |
| Podman | Runs the DSH stack | [[Guide-Podman]] |
| k3s | Small Kubernetes cluster | [[Guide-K3s]] |
| OPNsense | Firewall | [[Guide-OPNsense-and-Firewall]] |
| TrueNAS and SMB | File storage and media shares | [[Guide-NAS-and-Media-Mounts]] |
| Traefik, AdGuard Home, Jellyfin, Immich and others | Home services | [[Guide-Home-Services]] |
| AdGuard Home | DNS resolver | [[Guide-AdGuard-Home]] |
| DSH | Multi-sandbox agent stack | [[Guide-DSH]] |
| Keycloak, oauth2-proxy, Squid | Login and egress for DSH | [[Guide-SSO-and-Egress]] |
| Hermes Agent | Always-on agent | [[Guide-Hermes-Agent]] |
| Strata, LM Studio, Tailscale | Model access and private network | [[Guide-Model-Gateway-and-Tailscale]] |
| Tailscale role and `tailscale serve` | Private HTTPS for one guest | [[Guide-Tailscale]] |
| Rakazo | Self-hosted agent teammates (test guest) | [[rakazo]] |
| Cloudflare | DNS, certificates, tunnels and app deployment | [[Guide-Cloudflare]] |
| SSH, ufw, fail2ban, gitleaks | Security and secret scanning | [[Guide-Security-and-Scanning]] |
| OpenSpec | Change workflow | [[Guide-OpenSpec]] |
| Obsidian | Documentation vault | [[Guide-Obsidian-Vault]] |

## Where the private things are
| What | File (gitignored) |
|---|---|
| Proxmox address and API token, guest identity | `terraform/homelab/stacks/<stack>/terraform.tfvars` |
| Terraform state | `terraform/homelab/stacks/<stack>/terraform.tfstate` (operator machine only) |
| Which key and user reach which guest | `ansible/inventory/connection.yml` |
| Generated inventory | `ansible/inventory/hosts.yml` |
| Shared secrets and tokens | `ansible/inventory/group_vars/all/private.yml` |
| Per-host settings | `ansible/inventory/host_vars/<host>.yml` |
| The private list of every VM, node, address, MAC | `docs/private/` |
| Live addresses, logins, tokens and DNS records | Obsidian notes `Deployed/Current-Deployment` and `Deployed/DNS-Records` |

## First ten minutes
1. Run `git status` and `git log --oneline -5` in the repository.
2. Run `openspec list` to see open changes.
3. Open the Obsidian note `Current-Deployment` for addresses and logins.
4. Open the Proxmox web page: `https://<node-address>:8006`.
5. Check the cluster on a node: `pvecm status`. Expect two votes and `Quorate: Yes`.
6. SSH to the controller. The command is in `Current-Deployment`.
7. Read [[System-Overview]], then [[Provisioning-Pipeline]].

## Common jobs
| Job | Do this |
|---|---|
| See what is deployed | Open `Current-Deployment` and `DNS-Records`. Refresh them with the export script ([[Guide-Obsidian-Vault]]) |
| Add or change a guest | [[Guide-Terraform]], then [[Guide-Ansible]] |
| Deploy a service | [[Guide-Docker-and-Compose]] |
| Reach a sandbox agent | [[Guide-DSH]] or [[Guide-Hermes-Agent]] |
| Plan a larger change | [[Guide-OpenSpec]] |
| Rebuild after a disaster | [[recovery-runbook]] |
| Check for leaked secrets | [[Guide-Security-and-Scanning]] |
