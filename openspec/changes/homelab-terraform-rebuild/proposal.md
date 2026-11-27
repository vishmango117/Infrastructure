# Proposal

## Why

The Homelab runs about sixteen guests across three Proxmox nodes. Most were built by hand, in two different hardware shapes, and a few appeared after the last recorded snapshot. If the estate were lost, nothing in the repository could rebuild it: there is no Terraform for the Homelab, no ordered recovery procedure, and no current backups of the running guests (only stale dumps of a few retired or old guests). What runs inside each guest (users, hardening, Docker, k3s, mounts, compose projects) was also set up by hand, so even a correctly shaped empty VM would still need everything redone from memory. The aim is that every guest is modelled as code in two layers, Terraform for the shell and Ansible for what runs inside, so the Homelab can be rebuilt, or redeployed onto new hardware, from this repository plus a short list of manual steps.

## What Changes

- Add a reusable Terraform layer for the Homelab, with one Stack (one local state) per Role, covering every guest except the NAS: coreservices, gameservices, dns (two VMs), media, remote-access, finance, k3s-main, controller, firewall, windows-desktop, data-platform and dev-sandbox.
- Add VM modules for the two hardware shapes in use today (the older hand-built shape and the cloud-init shape), plus an Appliance shape for vendor-OS guests. Both shapes are kept; converging them is a later phase.
- Add a Golden image template stack that makes a template exist on every node, including the node that has none today.
- Import the Live VMs with a zero-change plan, one at a time, and record each guest's shape faithfully so a rebuild reproduces it.
- Add an Ansible layer for every Standard VM Role: a generated inventory, a Baseline role (updates, admin user and keys, key-only SSH, firewall, fail2ban), Installation roles (Docker, k3s server and agent, media mounts, RustDesk), and a compose-services role that deploys each Role's compose projects from the repository. The Windows guest is excluded; the firewall is configured through its API by a dedicated role instead.
- Replace k3s-main with three new nodes (one control plane, two workers, one per Proxmox node) built alongside the old ones, and remove the old nodes once the new ones are verified and the owner confirms. k3s itself is installed and joined by Ansible.
- Add a recovery-order runbook naming, for each Role, its Terraform Stack and its Ansible playbook: firewall and dns, then the controller, then every other Role. The NAS is a prerequisite restored under its own change.
- Replace the unconfigured firewall guest with a new OPNsense VM built from scratch: a Terraform Stack creates the shell (installer attached, LAN interface left disconnected), the owner runs the installer once, and Ansible applies the configuration from the repository, so the firewall is rebuilt from code rather than from an export. It is built and configured but **not placed in the network path**; the old firewall guest is removed only after the owner confirms.
- Add preparation steps before any import: take manual `vzdump` backups of the protected Live VMs (coreservices and both dns), and rotate the Proxmox API token once imports are done.
- Exclude the NAS from this change. Its Terraform Stack, rebuild runbook and the TrueNAS CORE to SCALE migration belong to a separate change.
- Document deferred phases so they are not lost.

No **BREAKING** changes: imports must produce zero-change plans, Ansible runs against Live VMs only in check mode (or against a copy), and the only guests removed are the two old k3s-main nodes, after the new nodes are verified and the owner confirms.

## Capabilities

### New Capabilities
- `homelab/vm-modules`: reusable Terraform modules that express a guest's Role, Profile and hardware shape (older shape, cloud-init shape, Appliance shape).
- `homelab/golden-image`: a Golden image template on each node, built and described by Terraform.
- `homelab/live-vm-import`: importing Live VMs into per-Role Stacks with a zero-change plan, under the live-system rules.
- `homelab/vm-configuration`: the Ansible layer that configures what runs inside each Standard VM Role (Baseline, Installation, compose services) and how it is applied safely.
- `homelab/k3s-main`: the three-node k3s-main Stack (one control plane, two workers) and its replacement of the old nodes.
- `homelab/recovery-order`: the ordered recovery procedure and the preparation steps it depends on.

### Modified Capabilities
<!-- None: the project has no existing specs. -->

## Impact

- New files under `terraform/homelab/` (modules and Stacks), `ansible/` (inventory generator, roles, playbooks) and runbooks under `docs/`; no change to `terraform/aws/`.
- Real values (addresses, MACs, IDs, serials, tokens) stay in gitignored `*.tfvars` and `docs/private/`; committed files carry `.example` versions only.
- Terraform uses the `bpg/proxmox` provider against the Proxmox cluster API with an API token.
- Live VMs are touched only by imports and read-only checks; Ansible runs against them only in check mode or against a copy. Applying Baseline for real to Live VMs is a later, separately approved step.
- Ansible runs from the controller guest, with per-Role SSH keys; secrets stay in gitignored host variables and env files.
- `docs/proxmox-inventory.md` and the Role table need updating, since every Role is now managed.

## Out of Scope (deferred phases)

1. A PBS VM or other backup device, with a Terraform-managed backup schedule.
2. The NAS: its Terraform Stack, rebuild runbook, OS type correction and the TrueNAS CORE to SCALE migration (a separate change).
3. Converging the older VM shape onto the cloud-init shape.
4. An optional Packer Windows template.
5. Applying Baseline for real to Live VMs, moving them off personal user accounts, and Ubuntu upgrades.
   Putting the firewall in the network path (gateway cutover), re-addressing servers, and any router change. The router is managed and stays untouched.
6. Remote Terraform state.
