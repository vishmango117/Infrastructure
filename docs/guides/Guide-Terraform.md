---
tags: [guide, terraform]
---
# Terraform

## What it is
Terraform reads text files that describe infrastructure and makes the real infrastructure match. Here it creates Proxmox guests through the `bpg/proxmox` provider (version `~> 0.111`).

## How it is organised
- One **Stack** per Role: `terraform/homelab/stacks/<stack>/`. Each Stack has its own state.
- Three **modules** in `terraform/homelab/modules/`: `vm-legacy`, `vm-cloudinit`, `vm-appliance`. A fourth, `profiles`, holds the sizes. See [[homelab-vm-shapes]].
- Real values go in `terraform.tfvars` in each Stack. That file and `*.tfstate` are gitignored.
- `stacks/_template` is the start for a new Stack. Copy it. Never apply it.

## Where the state lives
**Only on the operator machine**, as `terraform.tfstate` in each Stack. No remote state exists. If you lose it, you must re-import each guest. Back it up somewhere private and encrypted. See [[import-procedure]].

## Everyday commands
Run these inside a Stack directory.
```sh
terraform init                       # first time only
terraform fmt && terraform validate
terraform plan -detailed-exitcode    # exit 0 = no change, 2 = changes, 1 = error
terraform apply
terraform apply -refresh-only        # copy reality into state, change nothing
terraform state list
terraform destroy                    # removes only this Stack's guests
```

## Add a new guest
1. Copy `stacks/_template` to `stacks/<new-stack>`.
2. Add `main.tf` with one `module "guest"` using `vm-cloudinit`. Set cores, memory and disk, or a Profile.
3. Copy `terraform.tfvars.example` to `terraform.tfvars` and fill it. Pick a free VM ID.
4. Run `plan`. It must show exactly one guest to add.
5. Run `apply`. See the wait note below.
6. Map the Stack to an Ansible group in `ROLE_GROUPS` in `ansible/inventory/generate.py`.
7. Run `python3 ansible/inventory/generate.py`.

## Gotchas found here
- **First apply of a clone looks stuck for 2 to 4 minutes.** Terraform waits for the guest agent. The Golden image lacks it. Run Ansible Baseline at the same time, or install `qemu-guest-agent` by hand.
- **Two SSH keys in `ssh_public_keys` fail** with `SSH public key validation error` from Proxmox. Use one key.
- **A wrong `node_name` plans a replacement.** Fix the variable. Never apply a replacement of a Live VM.
- **Stale state in another Stack can claim a VM ID.** Check `terraform state list` and the Proxmox list before you reuse an ID.
- **`ignore_changes = [clone, operating_system]`** is set on cloud-init guests. A changed template ID does nothing to an existing guest.
- **A pending memory change** (see [[Guide-Proxmox]]) does not show in `plan`. After `apply -refresh-only`, the state matches the configuration.
- Import rule: a Live VM enters Terraform with a plan that shows **no changes**. Change the Stack to match the guest, never the guest.

Other pages: [[golden-image]], [[import-procedure]], [[Provisioning-Pipeline]], [[Terraform-Stacks]].

## Back up the state
State files are local and ignored by git. Copy them after every apply:
```sh
STATE_BACKUP_DIR="<backup-folder>" scripts/backup-tfstate.sh
```
- The script copies each `terraform.tfstate` to `<backup-folder>/<stack>/`. When a state changed, it keeps the old copy with a timestamp.
- Point `STATE_BACKUP_DIR` at a synced folder outside the repository. State holds no passwords (checked), but keep the folder private.
- To restore, copy a file back to `terraform/homelab/stacks/<stack>/terraform.tfstate`, then run `terraform plan`.
