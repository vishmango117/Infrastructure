# Design

## Context

The Homelab is a three-node Proxmox cluster with per-node, non-shared VM storage. A read-only API pull and SSH checks showed:

- Two generations of guests coexist. The older, hand-built shape uses one boot disk on the thin pool, a virtio network interface with the firewall flag on, no cloud-init and no tags. The newer shape is cloned from a template with cloud-init, a different SCSI controller, the firewall flag off and tags.
- Special guests: the firewall (vendor OS, different disk bus and NIC model), a Windows desktop (an unfinished install) and the controller (agent off). The NAS (TrueNAS CORE with two raw passthrough disks) is excluded from this change and handled by a separate one.
- Two guests (remote-access and finance) were hand-built after the last recorded snapshot, on the node that has no Golden image template.
- Cluster storage includes a network share mounted on every node, served by the NAS guest itself. No backup files or backup jobs exist anywhere.
- Inside the guests, configuration was done by hand. The repository's Ansible is a skeleton (one starter playbook and an example inventory). The controller guest exists and is where Ansible runs from, with one SSH key per Role. Compose files and facts for four Live VMs are captured privately; the first Live VMs run personal user accounts, and the new k3s nodes use the `administrator` admin user.
- The Proxmox API token works against all three nodes. The repo is public: real addresses, MACs, IDs, serials and tokens must not be committed. Terraform state is local and gitignored, one per Stack.

See proposal.md for motivation and the deferred phases.

## Goals / Non-Goals

**Goals:**
- Every guest is declared in a per-Role Stack and can be recreated, or created on new hardware, from the repository plus gitignored values.
- Live VMs are imported with zero-change plans and are not altered in the process.
- The recovery path is written down in dependency order, including every manual step.
- Every Standard VM Role has an Ansible definition (Baseline, Installation, services) that reproduces what runs inside it, and a rebuilt guest reaches working state with Terraform then Ansible.

**Non-Goals:**
- Converging the two guest shapes.
- Backups, restores, or any remote state.
- Applying Baseline for real to Live VMs, migrating them off personal users, Ubuntu upgrades, or changing which services run.
- The NAS (Stack, runbook, TrueNAS CORE to SCALE migration).
- Building vendor OS images with Packer.

## Decisions

**1. Three module shapes, not one flexible module.**
`vm-legacy`, `vm-cloudinit` and `vm-appliance` mirror the shapes observed. A single module with many toggles would be harder to keep at zero-diff for imports. Alternative: one module with a `shape` switch. Rejected because the settings that differ (controller, clone, cloud-init block, NIC model, disk bus) would make most variables conditional.

**2. One Stack per Role, local state each.**
Matches the existing glossary and the earlier plan. Alternative: one Stack for the whole Homelab. Rejected: a mistake in one guest could plan changes to all, and importing one VM at a time is clearer.

**3. Import first, converge later.**
Imports match live values using overrides. This satisfies "keep both generations first" and keeps imports reversible. Alternative: rebuild every guest in the cloud-init shape now. Rejected: destructive, and no backups exist.

**4. A template Stack fills the missing node.**
Terraform builds the missing Golden image from the node's stored cloud image, because clones cannot cross nodes. The existing templates are only read or imported, not rebuilt. Alternative: Packer. Rejected: the existing templates already work, and one more node does not justify a new tool.

**5. The NAS is out of this change.**
Its disk attach needs privileges the API token lacks, and its rebuild and CORE to SCALE migration are a separate piece of work with their own spec. This change treats the NAS as an external prerequisite in the recovery order. Alternative: keep a NAS Stack here. Rejected: the migration would replace it, so the work would be thrown away.

**6. Appliance and Windows guests are modelled by shape only.**
Terraform records the shell so it can be recreated, and the runbook states the vendor OS install and the config restore are manual. A Windows template via Packer is deferred.

**7. k3s-main is replaced alongside, not in place.**
Three new nodes (one control plane, two workers, one per Proxmox node) are cloned from each node's Golden image template and boot-tested before anything is removed. The old nodes are removed only after the new ones are verified and the owner confirms, and the old state is archived first. Terraform creates the nodes with cloud-init identity only.

**8. Recovery order puts the firewall and dns first, with the NAS as an external prerequisite.**
Services pull data and compose files from the NAS, and dns and the firewall are needed for everything else. Order: nodes, templates, NAS (own runbook), firewall and dns, controller, other Roles. Each step names its Stack and its playbook.

**9. Secrets and real values are never committed.**
Variables come from gitignored `*.tfvars`, with committed `.example` files. Config exports (firewall) live in the gitignored private area plus a second copy off the guest. The import token is rotated after verification.

**10. Ansible configures every Standard VM Role in three layers.**
Baseline (updates, packages, admin user and keys, key-only SSH, firewall, fail2ban), then Installation per Role (Docker, k3s server or agent, media mounts, RustDesk), then compose services deployed from compose files kept in the repository. This matches the glossary (Baseline, Installation, Service). Alternative: cloud-init user data only. Rejected: it runs once at first boot, so it cannot be re-applied, checked or kept in step with a running guest.

**11. The inventory is generated, never committed.**
A small generator reads each Stack's addresses and Role into a gitignored `hosts.yml` with a group per Role. Alternative: a hand-written inventory. Rejected: addresses are private and would drift from Terraform. Secrets live only in gitignored host variables and env files; no vault file is committed, even encrypted.

**12. Live VMs get check mode first, on a copy first.**
Roles describe what each Live VM runs today (taken from the private compose snapshots). They are run with `--check --diff` against a throwaway copy, then in check mode against the live guest, one VM at a time, with no firewall reset. Applying Baseline for real to a Live VM is a separate, approved step. The blank new k3s nodes are the first real targets, because nothing on them can be lost.

**13. k3s is installed and joined by Ansible.**
The nodes have no k3s after Terraform. A server role installs the control plane, an agent role joins workers using a token supplied from a gitignored source. This replaces any idea of passing the token through Terraform; the API token has no snippet access and cloud-init user data is run once only.

**14. The Windows guest is excluded from Ansible.**
It keeps "Terraform shell plus manual install". The firewall is handled by decision 15.

**15. The firewall is built from scratch, configured through its API, and kept out of the network path.**
The existing firewall guest was installed but never configured, so there is nothing to export. A new guest is created by Terraform with the installer attached and a WAN interface on the existing bridge; the LAN interface is created disconnected so nothing it does can reach the network (a firewall with DHCP on the LAN side would otherwise compete with the router). The owner runs the installer and creates an API key once, then an Ansible role applies interfaces, DHCP, DNS and rules through the API. Rebuild is then Terraform shell, installer, Ansible, with no config export needed. Alternative: export the old guest's config (nothing to export). Rejected. Becoming the gateway needs a VLAN-capable path across the three nodes and re-addressing every server, and the router cannot be changed, so cutover is a later decision. The old guest is removed only on owner confirmation.

## Risks / Trade-offs

- [No resilient backups] Recovery is limited to shells, configuration and data on the NAS. → The runbook says so plainly; manual backups of the protected Live VMs before imports; backups are the first deferred phase.
- [A firewall with a DHCP server on the home network would hijack its clients] → The LAN interface is created disconnected and no DHCP service is enabled until the owner chooses a network design.
- [The firewall's web page is blocked on the WAN side by default, locking out the installer's address] → The first configuration allows the owner's address, and the install uses the Proxmox console.
- [A Role definition drifts from what a Live VM actually runs] → Check-mode runs against copies and live guests reveal differences; fix the role, never the guest.
- [Ansible changes a Live VM by accident] → Check mode only, one VM at a time, copy first, no firewall reset; real application is a separate approval.
- [Ansible does not restore data] → Data comes from the NAS and the services' own exports; this is stated in the runbook.
- [Secrets leak into the repository] → Secrets only in gitignored host variables and env files, with `.example` files; the repository's secret scan runs on the new files.
- [The NAS is a single point of failure and hosts the backup share] → Handled in its own change; this plan lists it as an external prerequisite.
- [Imports can show drift from CPU type, balloon or boot order] → Fix the Stack to match the guest; never apply a plan that modifies a Live VM during import.
- [Free space is small on one node] → Keep roughly 30 GB free on that node; delete copies after testing.
- [Hand-built guests with unfinished installs] → Record as found; do not finish them here.
- [A staged image in the wrong format makes a template that cannot boot] → Name the file `.qcow2` and boot-test a clone before relying on the template.

## Migration Plan

1. Complete preparation: manual backups of the protected Live VMs.
2. Build the module shapes and the template Stack; create the missing template.
3. Import Live VMs one at a time, each tested on a copy first, starting with the gameservices Role as the tracer bullet, then the others, each ending in a zero-change plan.
4. Add the appliance and desktop Stacks by shape.
5. Build the three new k3s nodes alongside the old ones, verify them, and remove the old ones on confirmation.
6. Build the Ansible layer: inventory generator, Baseline (proved on the blank k3s nodes), Installation and service roles, then check-mode runs on copies.
7. Write the recovery runbook and update the inventory docs.
8. Rotate the API token.

Rollback: an import is reversible by removing the resource from state without touching the guest. Ansible roles are reversible by not applying them. The only destructive step (removing the old k3s nodes) needs explicit confirmation and was taken after verification.
