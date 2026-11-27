# Homelab VM shapes

Every guest is declared with exactly one of three modules in `terraform/homelab/modules/`. Both generations of Standard VM are kept as they are; converging them is a later phase.

| Shape | Module | Use for | Notable settings |
|---|---|---|---|
| Older | `vm-legacy` | Live VMs built by hand before this repository managed them | SeaBIOS, i440fx, `virtio-scsi-single`, `scsi0` boot disk, NIC firewall flag on, no cloud-init |
| Cloud-init | `vm-cloudinit` | New Standard VMs cloned from the Golden image on the same node | `virtio-scsi-pci`, serial console, admin user and static address from cloud-init, NIC firewall flag off |
| Appliance | `vm-appliance` | Vendor OS and desktop guests (firewall, Windows) | Explicit disk bus, NIC model, boot order and CD-ROMs; Terraform creates the shell, the OS install and config restore are manual |

The NAS does not use these modules; it has its own Stack (see the NAS runbook).

## Choosing a shape

1. Is it a vendor OS or a Windows guest? Use `vm-appliance`.
2. Is it new, and a Golden image template exists on its node? Use `vm-cloudinit`.
3. Is it an existing hand-built Ubuntu guest? Use `vm-legacy` and match the live values.

## Sizing

Sizes come from a Profile in `modules/profiles` (`small`, `medium`, `large`, `memory-heavy`). A guest that differs from every Profile sets `cores`, `memory`, `balloon` or `disk_size` explicitly; an imported guest must match its live values exactly.

A throwaway guest with a smaller disk than any Profile (the `cs-test` Stack uses 4 cores, 6144 MB, 32 GB) sets `cores`, `memory` and `disk_size` explicitly instead of editing a Profile. Changing a shared Profile resizes every imported guest that uses it: a Live VM's disk cannot shrink, so a Profile change must wait until no Live VM depends on it. Disk growth later is possible; shrinking is not.

## Example

```hcl
module "example" {
  source      = "../../modules/vm-legacy"
  node_name   = var.node_name
  vm_id       = var.example_vm_id
  name        = "example"
  profile     = "large"
  mac_address = var.example_mac_address
  on_boot     = false
}
```

Declare the three variables in the Stack and set them in its gitignored `terraform.tfvars`. Run `terraform init -backend=false`, `terraform validate` and `terraform plan -refresh=false` from a Stack directory that also declares the `proxmox` provider (see `stacks/_template`). The plan shows one guest to add with 4 cores, 6144 MB memory and a 128 GB `scsi0` disk. Real values (IDs, MACs, addresses, tokens) never go in committed files.

## Known import risks

- A guest with no balloon setting on the live VM may plan a change to its balloon value. Fix the Stack to match; never change the live guest.
- Read-only identifiers (SMBIOS UUID, VM generation ID) are never set by a module.
