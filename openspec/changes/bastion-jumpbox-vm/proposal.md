# Proposal

## Why

The Homelab has no single, locked-down way in. The owner reaches guests from outside the home network through whatever each tailnet happens to route, and a guest with a key-only account has no console login at all. A small jumpbox on the second Proxmox node gives one hardened entry: reachable only over Tailscale, able to reach only an approved list of LAN devices, and holding no keys. A generated console password for `administrator`, recorded in the private Masterlist, gives a recovery path through the Proxmox console.

## What Changes

- Add a new Standard VM, the jumpbox, with a Terraform Stack `terraform/homelab/stacks/bastion/`. The Role is named `bastion` (the name `JumpBox` is already the stopped RustDesk guest in the `remote-access` Stack). The guest is created on node the second node, cloned from the Golden image template on that node, with the `small` Profile.
  - Reuse `modules/vm-cloudinit`; no new Terraform module.
  - Keep VM ID, MAC, address, gateway, template ID and SSH keys in a gitignored `terraform.tfvars`.
- Add an Ansible role `bastion` that locks the guest down:
  - Inbound: SSH only, only on the Tailscale interface. No inbound from the LAN.
  - Outbound: default deny. Allowed only to the approved LAN device list (address and ports per device), plus the few public ports that Tailscale, DNS, time and HTTPS apt need. Every other private address is denied.
  - SSH forwarding limited to the same list (`PermitOpen`). The jumpbox holds no private keys; clients use `ssh -J` with their own key.
- Reuse the `tailscale` role (from the in-flight change `rakazo-ai-sandbox-03`) to join the guest to the tailnet.
- Extend the Baseline role with small, defaulted options: firewall rules with a direction, an interface and a destination; a default outgoing policy; and an opt-in generated console password for `administrator`.
- Generate the `administrator` password with Ansible's `password` lookup (strong, random, kept on the controller in a gitignored file, stable across runs). SSH password login stays off; the password serves the Proxmox console only.
- Extend `scripts/obsidian-export.py` so the generated password appears in the vault Masterlist note `Deployed/Current-Deployment.md`, with the guest name, console username and the source file.
- Wire the guest into the inventory generator, `site.yml`, host variables, docs and the vault Decision note.

No **BREAKING** changes. No existing guest changes unless the owner opts in to the console-password option for it.

## Capabilities

### New Capabilities
- `homelab/bastion-vm`: the jumpbox as a cloud-init Standard VM on the second node — additive Terraform, identity from gitignored inputs, inventory membership, hostname-scoped plays and scoped destruction.
- `homelab/bastion-access-control`: tailnet-only inbound, allow-list-only outbound, forwarding limited to approved destinations, no stored keys, and a staged lockdown that never cuts the operator off.
- `homelab/admin-console-password`: an opt-in generated `administrator` console password — strong, random, stable, never in the repository, SSH password login still off, and written to the vault Masterlist by the export script.

### Modified Capabilities
None. `openspec/specs/` is still empty.

## Impact

- New files: `terraform/homelab/stacks/bastion/`, `ansible/roles/bastion/`, `ansible/inventory/host_vars/bastion_01.example.yml`, `docs/bastion.md`.
- Changed files: `ansible/roles/baseline/` (defaults and tasks), `ansible/inventory/generate.py` (`ROLE_GROUPS`), `ansible/playbooks/site.yml`, `.gitignore` (`**/inventory/credentials/`), `scripts/obsidian-export.py`, `ansible/inventory/group_vars/all/private.example.yml`, `docs/ansible.md`, `docs/service-catalog.md`, `docs/proxmox-inventory.md`, `docs/recovery-runbook.md`, `docs/security.md`, `docs/guides/Guide-Security-and-Scanning.md`, `docs/guides/Guide-Tailscale.md`, `CONTEXT.md` (glossary entry for the jumpbox).
- Depends on the `tailscale` role from `rakazo-ai-sandbox-03`. Apply that change's role first, or archive it first.
- New secrets, all gitignored: the generated console password file per guest (`ansible/inventory/credentials/`), and the Tailscale join (by hand or `tailscale_auth_key`).
- The controller needs a path to the jumpbox after lockdown: the controller joins the tailnet, or Ansible runs from a tailnet device. This is an owner action.

## Out of scope

1. Network-level rules on OPNsense. The firewall is not in the path (`opnsense_in_path: false`). This change is host-level (`ufw`).
2. Restricting the target guests so they accept SSH only from the jumpbox. That would lock out the controller and every Ansible run. Each target keeps its own `baseline_ssh_from`.
3. Session recording, MFA, certificate-based SSH, and Tailscale SSH.
4. Reusing or renaming the existing `JumpBox` guest (VM `remote-access`, RustDesk).
5. Turning on the console password for existing Live VMs. The option exists; enabling it per guest is a separate decision.
6. Changing `rakazo-ai-sandbox-03`. The two changes share only the `tailscale` role.
