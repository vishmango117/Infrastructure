# Importing a Live VM into Terraform

A Live VM is a guest built by hand before this repository managed it. Importing it records its current shape in a Stack **without changing it**. The rule is a plan that reports **no changes**.

## Before you start

- The guest has a fresh backup (a manual `vzdump`) and the Proxmox console is open.
- You work on **one VM at a time**, and you try the Stack on a **throwaway copy first**.
- Real values (IDs, MACs, addresses, token) go in the Stack's gitignored `terraform.tfvars`. Copy `terraform.tfvars.example`.

## Steps

1. **Copy the guest.** Restore its backup into a new VM ID (this also proves the backup), or full-clone it. Name the copy `tf-test-<role>`, tag it `tf-test`, and leave it **stopped**. Never start a copy next to its original: it has the same OS-level identity.
2. **Write the Stack.** Pick the module that matches the guest's shape (see `homelab-vm-shapes.md`) and set the live values exactly: cores, memory, balloon, disk size, CPU type, agent, start-on-boot, boot order, NIC model and firewall flag.
3. **Import the copy** into a separate state file:
   `terraform import -state=terraform.tfstate.copy-test -var-file=test-copy.tfvars '<module address>' <node>/<vm id>`
4. **Plan against the copy** with the same two options. Expect **No changes**. Fix every difference in the Stack (see the rules below) until it is clean.
5. **Import the live guest** with the real `terraform.tfvars` into the default state. This only writes state; it does not touch the guest.
6. **Plan the live guest.** Expect **No changes**, and check the guest's power state is unchanged.
7. **Delete the copy** once both plans are clean (check its name and tag first), and remove the copy's state file.

## Drift-fix rules

- The **Stack is corrected to match the guest**. The guest is never changed to match the Stack during an import.
- Never apply a plan that modifies a Live VM while importing.
- A setting the live guest does not have is omitted in the Stack (pass `null`), not set to a default. Examples that planned a change until omitted: an explicit "agent off", an OS type of `other`, a start-order entry the guest lacks.
- A settings block the provider cannot read back after import (a CD-ROM drive) is ignored on drift so it does not plan an add; a freshly created guest still gets it.
- A `clone` block on an imported guest would force replacement; it is ignored on drift.
- Read-only identifiers (SMBIOS UUID, VM generation ID) are never set.
- The provider supports only one CD-ROM drive per VM. Model the main image and attach any other by hand.

## Stopped and unfinished guests

Import them as found. A stopped guest stays stopped (`started = false`). A guest with installer media still attached keeps it recorded; do not finish its install here.

## Keep thin-pool space in mind

Each copy takes real space on its node's thin pool. Check free space first, and delete copies as soon as their tests pass. The second node has little room (tens of GB); the larger node has hundreds.
