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

### Size tiers

New guests are sized from the owner's tiers. A Profile exists for some of them; the others are set explicitly in the Stack (`cores`, `memory`, `disk_size`), the way `bastion`, `pbs` and `keycloak` do.

| Tier | vCPU | Memory | Boot disk | Profile today |
|---|---|---|---|---|
| Micro | 1 | 2 GB | 16 GB | `small` (it also sets a balloon minimum) |
| Micro-plus | 2 | 2 GB | 16 GB | none: explicit values (`keycloak`) |
| Small | 2 | 4 GB | 32 GB | `medium` |
| Medium | 4 | 8 GB | 32 GB | none |
| Medium (upsize storage) | 4 | 8 GB (assumed; the owner gave no figure) | 64 GB | none |
| Large | 8 | 16 GB | 64 GB | none |

Memory is fixed (no balloon) on new guests, so check the node's free memory before placing one. A guest that deviates from a tier states why in its Stack comment.

A throwaway guest with a smaller disk than any Profile (the `cs-test` Stack uses 4 cores, 6144 MB, 32 GB) sets `cores`, `memory` and `disk_size` explicitly instead of editing a Profile. Changing a shared Profile resizes every imported guest that uses it: a Live VM's disk cannot shrink, so a Profile change must wait until no Live VM depends on it. Disk growth later is possible; shrinking is not.

### A guest shared by two workloads (`ai-sandbox-01`)

`ai-sandbox-01` runs the DSH stack and Hermes Agent on one 8 vCPU, 8192 MB, 64 GB guest (set explicitly; variables `cores`, `memory`, `disk_size` in the Stack). Its resource budget is recorded in `docs/operations-runbook.md`, section "Growing a shared guest": grow it only through the Stack variables, after the measured memory, disk or load thresholds are breached and node headroom has been checked. Hermes is capped separately by `hermes_agent_memory_max` (3 GiB) in its systemd user slice.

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

## Create a new VM (checklist)

Every guest gets its own SSH key pair in `~/.ssh/HomeServer/` on the operator machine. The folder is outside the repository. Never commit a key.

1. Choose the shape and copy the nearest Stack (`stacks/_template`, or a Stack of the same Role). Write the Stack's `main.tf`, `variables.tf` and `terraform.tfvars.example` with placeholders only.
2. Make the key pair. Name it after the Role:
   ```sh
   ssh-keygen -t ed25519 -N "" -C "<role>-role" -f ~/.ssh/HomeServer/<role>
   ```
   The private file is `~/.ssh/HomeServer/<role>` (mode 600). The public file is `<role>.pub`.
3. Fill the gitignored `terraform.tfvars`: node, VM ID, name, template ID, address, gateway, DNS servers. Put the public key in `ssh_public_keys`. Use one key only; Proxmox rejects two.
4. Copy the pair to the controller, so Ansible can use it:
   ```sh
   scp ~/.ssh/HomeServer/<role> ~/.ssh/HomeServer/<role>.pub <controller>:.ssh/HomeServer/
   ssh <controller> chmod 600 .ssh/HomeServer/<role>
   ```
5. Run `terraform init -backend=false`, `terraform validate` and `terraform plan`. The plan must add exactly one guest. Then apply. The apply waits for the guest agent, which Baseline installs, so run Baseline while it waits.
6. Add the Stack to `ROLE_GROUPS` in `ansible/inventory/generate.py`, then run `python3 ansible/inventory/generate.py`.
7. Add the Role to the gitignored `ansible/inventory/connection.yml` with `ansible_user: administrator` and `ansible_ssh_private_key_file: ~/.ssh/HomeServer/<role>`. Add the same entry, with placeholders, to `connection.example.yml`.
8. If the guest must trust only its own key, set `baseline_admin_authorized_keys` to that public key in the gitignored `host_vars/<host>.yml`. Baseline adds keys; it never removes the cloud-init key.
9. Run Baseline from the controller: `ansible-playbook playbooks/site.yml --limit <host>`. Check that SSH works with the Role key and that `sudo -n true` succeeds.
10. Add the guest to `~/.ssh/config` on the operator machine, so that `ssh <guest>` works with the key you already have. Name the `Host` like the guest. Do this for every new guest, in the same session:
    ```sshconfig
    Host <guest-name>
        HostName <guest-address>
        User administrator
        IdentityFile ~/.ssh/HomeServer/<role>
        IdentitiesOnly yes
    ```
    Test it with `ssh <guest-name> 'hostname; id -un'`. When the guest joins Tailscale, add a second `Host ts-<guest-name>` with the MagicDNS name as `HostName`. `IdentitiesOnly yes` stops SSH from offering every key in the agent, which can trip fail2ban. The file is outside the repository, so the address stays private.
11. Run `scripts/backup-tfstate.sh` so the new state file is copied. Update the docs that list guests (see `docs/proxmox-inventory.md`).

### Keys that live on other hosts
- The controller keeps older per-guest keys in `~/.ssh/ansible/`. Copy any that are missing into the Mac folder: `scp <controller>:.ssh/ansible/<key> <controller>:.ssh/ansible/<key>.pub ~/.ssh/HomeServer/`. Keep mode 600 on the private file.
- Compare keys by fingerprint, not by name: `ssh-keygen -lf <key>`. The same fingerprint means the same key.
- Test a key with one login only: `ssh -i ~/.ssh/HomeServer/<key> -o IdentitiesOnly=yes -o BatchMode=yes <user>@<host> true`. Many wrong tries can trip fail2ban on a guest that has Baseline.

### A rebuilt guest shows a changed host key
SSH stops with `REMOTE HOST IDENTIFICATION HAS CHANGED`. A rebuilt guest causes this, but an attacker could too. Check first:
1. Read the key from two machines: `ssh-keyscan -t ed25519 <ip> | ssh-keygen -lf -` on the Mac and on the controller.
2. If both show the same fingerprint, run `ssh-keygen -R <ip>` on each machine and scan again with `ssh-keyscan -t ed25519 -H <ip> >> ~/.ssh/known_hosts`.

