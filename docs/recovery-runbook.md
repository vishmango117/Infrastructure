# Recovery runbook

How to rebuild the Homelab after a total loss, in dependency order. For each Role this names the Terraform Stack, the Ansible playbook and the manual steps. Real values (addresses, IDs, keys) live in the gitignored files described in `ansible.md` and the private Masterlist.

## What this can and cannot restore

- Terraform recreates each guest's **shell** (CPU, memory, disks, NIC). Ansible reproduces what **runs inside** it. Neither restores **data**.
- Data comes from the NAS, from git, and from each service's own exports.
- **No resilient backups exist yet.** There is no scheduled backup job. Manual backups were taken of the protected guests (coreservices and both dns) and are stored on the NAS-hosted share, so they do not survive losing the NAS. VM-level restore therefore depends on the deferred backup phase.
- The NAS is rebuilt under its own change and runbook. Everything below assumes it is back first.

## Order

| # | Role | Depends on | Terraform Stack | Ansible playbook | Manual steps |
|---|---|---|---|---|---|
| 0 | Proxmox nodes (two) | none | none | none | Install Proxmox on both nodes, join the cluster, create the API token, enable the Import content type on `local` storage. Both nodes must be up to create or migrate guests (two-node quorum) |
| 1 | Golden image templates | 0 | `templates` (larger node), `templates-<node>` (second node) | none | Stage the cloud image as `.qcow2` (see `golden-image.md`); build one per node that will host cloned guests, because clones cannot cross nodes |
| 2 | NAS | 0 | none (own change) | none | Rebuild per the NAS runbook; shares, users and ACLs come from its config export |
| 3 | firewall | 0 | `firewall` | none | Install the firewall OS from its installer image, then restore its exported configuration |
| 4 | dns | 0, 1, 3 | `dns` | `site.yml --limit dns` | Restore `adguard/confdir`, the DNS records file and the Traefik config from backup |
| 5 | controller | 0, 1, 3 | `controller` | none yet | Install Ansible and place the per-Role SSH keys (not yet described as a role) |
| 6 | coreservices | 0, 2, 3, 4, 5 | `coreservices` | `site.yml --limit coreservices` | Restore the photo library, databases and media config from the NAS and exports |
| 7 | gameservices | 0, 3, 4, 5 | `gameservices` | `site.yml --limit gameservices` | Restore world and server data |
| 8 | remote-access | 0, 3, 5 | `remote-access` | `site.yml --limit remote_access` | The RustDesk key pair is created on first start; re-issue it to clients |
| 9 | finance | 0, 3, 5 | `finance` | `site.yml --limit finance -e live_apply=true` | Make the key `~/.ssh/HomeServer/finance` first (see "Create a new VM" in `docs/homelab-vm-shapes.md`). Deploy the application from its own repository and restore its database dump |
| 10 | data-platform, dev-sandbox | 0, 3, 5 | `data-platform`, `dev-sandbox` | `site.yml --limit data_platform` / `dev_sandbox` (Baseline only) | Their contents are not described yet |
| 11 | k3s-main | 0, 1, 3, 5 | `k3s-main` | `k3s.yml` | None; the cluster join token comes from the gitignored vars. Nodes must span both Proxmox nodes; each is cloned from the template on its own node |
| 12 | windows-desktop | 0, 3 | `windows-desktop` | none | Install Windows from its installer image and attach the drivers disc by hand |
| 12a | cs-test (optional, throwaway) | 0, 1, 2, 3 | `cs-test` | `site.yml --limit cs_test` | Give it an address the production coreservices guest does not use |
| 13 | media (planned) | 0, 1, 2, 3, 5 | none yet (a new cloud-init Standard VM) | none yet | The old media guest was lost; this Role is built new, with no data restore |
| 14 | Hermes Agent (on `ai-sandbox-01`) | 0, 1, 2, 3, 5 | `ai-sandbox-01` (shared with DSH) | `site.yml --limit ai_sandbox_01 --tags hermes -e live_apply=true` | Reinstall through the `hermes_agent` role; restore `/home/hermes/.hermes` from an archive and the provider key from `private.yml`; Desktop connects over SSH with the Hermes Role key and `Host aisandbox01-hermes`. No web listener |
| 15 | ai-sandbox-03 (Rakazo) | 0, 1, 2, 3, 5 | `ai-sandbox-03` | `site.yml --limit ai_sandbox_03 -e live_apply=true` | Needs the Tailscale admin settings, an auth key and `private.yml` (keep `rakazo_encryption_key` from the old guest). Restore the `rakazo` Docker volumes from your archive. See `docs/rakazo.md` |

## What Terraform covers, per special guest

| Guest | Terraform covers | Manual |
|---|---|---|
| firewall | The shell: CPU, memory, IDE boot disk, e1000 NIC, boot order | Install the firewall OS, restore the exported configuration |
| windows-desktop | The shell, the main installer image attachment, start state (stopped) | Install Windows, attach the VirtIO drivers disc (the provider supports one CD-ROM drive per VM), licence |
| controller | The shell | Install Ansible, per-Role SSH keys |
| NAS | Out of scope (own change) | Own runbook |

## Moving guests between nodes

When a node is retired or its guests move, update each affected Stack's `node_name` in its gitignored `terraform.tfvars` **before** the next plan; a stale value makes the plan replace the guest (for example the Windows guest planned a replacement while its recorded node differed from the live one). A plan must show no replacement before any apply. Disk space on the target node must hold the whole disk: the second node cannot take a 128 GB disk.

## Applying a Role

1. Apply its Stack (a plan first; for a Live VM that already exists the plan must report no changes).
2. `python3 ansible/inventory/generate.py`.
3. Run its playbook. Live VMs are run in check mode first.
4. Restore the Role's data.

## Deferred phases and why

| Phase | Why deferred |
|---|---|
| A backup VM or device, with a scheduled backup | No spare hardware yet |
| The NAS change (Stack, rebuild runbook, CORE to SCALE migration, OS type fix) | Handled as a separate change |
| Converging the older VM shape onto the cloud-init shape | Risky without backups; both shapes are kept for now |
| An optional Packer Windows template | Not needed to recover; low priority |
| Applying Baseline for real to Live VMs, moving them off personal users, Ubuntu upgrades | Needs separate owner approval and a safe backup first |
| Remote Terraform state | Local state is kept per Stack |

## Credentials

Rotate the Proxmox API token after the imports are verified, and store the new one only in gitignored files. Rotate any token that was ever stored in plain text in a service's compose file.
