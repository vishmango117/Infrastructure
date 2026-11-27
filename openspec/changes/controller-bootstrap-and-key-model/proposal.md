# Proposal

## Why

The controller guest, where Ansible runs, is a hand-built Live VM imported as found, so it cannot be rebuilt from this repository. Its stored keys are mostly stale, and no Role gives automation its own identity: every guest is reached through personal accounts or a shared `administrator` account with whatever key happens to match. Rebuilding the controller from code and giving each guest its own automation key makes both the controller and the access to every other guest reproducible.

## What Changes

- Rebuild the controller in place as a cloud-init guest cloned from its node's Golden image template. It keeps its identity (VM ID, MAC address, address); cloud-init creates `administrator` with the operator public key only.
- Add an `ansible` automation account on every Standard VM: passwordless sudo, key-only login, one ed25519 key pair per guest.
- Add a playbook that creates the `ansible` account, generates each guest's key pair on the controller, and installs the public half on that guest. Re-running never regenerates an existing key.
- Keep exactly one operator key for `administrator`: its private half stays on the operator's machine and is never copied to the controller.
- Make the generated inventory carry the per-guest `ansible` user and key path, replacing the per-group `connection.yml` mapping for Standard VMs.
- Document the bootstrap order: the operator machine runs Terraform and Ansible once to build the controller, then the controller runs everything else.
- **BREAKING** The controller's current disk and everything on it are destroyed during the rebuild. A backup of its keys and scripts is taken first.

## Capabilities

### New Capabilities

- `homelab/automation-access`: the `administrator` and `ansible` accounts on Standard VMs, per-guest key generation, installation and verification, and what is stored where.
- `homelab/controller-role`: the controller as a rebuildable Role, cloned from the Golden image with cloud-init, and the bootstrap order that produces a working Ansible host.

### Modified Capabilities

<!-- None: openspec/specs/ is still empty. homelab-terraform-rebuild defines the Baseline and module layers this change builds on; its requirements are not changed here. -->

## Impact

- `terraform/homelab/stacks/controller/` changes from the legacy shape to the cloud-init shape; its old state entry is removed before the apply.
- New Ansible role and playbook for the automation account; `ansible/inventory/generate.py` emits per-guest connection variables.
- `docs/ansible.md` and the recovery runbook gain the bootstrap order and key locations.
- Guests that are powered off are skipped and picked up on a later run.
- Real addresses, key names and fingerprints stay in gitignored files; committed files carry placeholders only.

## Out of Scope

1. Rotating the Proxmox API token or any Cloudflare token.
2. A firewall or any network-path change.
3. Removing personal accounts from Live VMs, or applying full Baseline to them.
4. A secrets manager or vault for the per-guest keys.
5. The NAS.
