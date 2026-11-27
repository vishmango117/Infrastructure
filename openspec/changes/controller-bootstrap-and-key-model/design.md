# Design

## Context

See proposal.md - Why. Constraints from the current estate:

- The controller is an imported legacy-shape guest with no cloud-init. Of its five stored role keys, two are duplicated on the operator machine, one is rejected by the guest it was made for, and two point at guests that are off or gone.
- `baseline` creates `administrator` and installs public keys from the gitignored `group_vars/all/private.yml`. Nothing creates an `ansible` account or generates key pairs.
- `inventory/generate.py` builds `hosts.yml` from each Stack's Terraform state (`terraform show -json`). Connection settings come from a per-group `connection.yml`.
- The Live-VM guard in `site.yml` refuses real runs without approval; creating `ansible` is a narrow exception that touches only that account.
- Some guests are powered off and stay off; some have `administrator` with passwordless sudo, others only a personal account whose sudo needs a password.

## Goals / Non-Goals

**Goals:**
- A controller that can be rebuilt from this repository plus gitignored inputs.
- Every Standard VM reachable by automation with its own key, and no key shared across guests.
- Re-runs are safe: no key is regenerated and no guest is locked out.

**Non-Goals:**
- Replacing or removing personal accounts on Live VMs.
- Automated key rotation (an explicit, separate run, not part of this change).
- Backing up the keys to an external store.

## Decisions

**1. Two accounts, two key roles.** `administrator` is for the operator, one key whose private half stays on the operator machine. `ansible` is for automation, one key per guest, private halves on the controller only. Alternative: one shared automation key for all guests. Rejected: one leaked key opens every guest. Alternative: per-guest `administrator` keys held on the controller. Rejected: about thirty private keys on one host defeats the account split.

**2. Keys are generated on the controller, never on the operator machine.** The playbook delegates key generation to the controller (ed25519, mode 0600, one file per inventory host under the controller user's `~/.ssh/ansible/`). `force: false` makes re-runs a no-op. Alternative: generate before Terraform and inject through cloud-init. Rejected: cloud-init would need every key before apply, and it cannot cover imported guests.

**3. Bootstrap uses `administrator` plus the operator key; steady state uses `ansible` plus the per-guest key.** The access play pins `ansible_user` and the key at play level, which outranks inventory host variables, so no inventory edit is needed to bootstrap. Alternative: switch the inventory before the first run. Rejected: it breaks the guests that have no `ansible` yet.

**4. `generate.py` emits the per-guest user and key path.** Each Standard VM gets `ansible_user: ansible` and `ansible_ssh_private_key_file: ~/.ssh/ansible/<host>`. `connection.yml` keeps only API-style groups (the firewall). Alternative: keep per-group connection files. Rejected: it cannot express a different key per guest.

**5. A new small role, not an extension of `baseline`.** `baseline` stays about hardening; the role `ansible_access` owns the account, the sudoers drop-in (validated with `visudo`) and the authorized key. The playbook has its own guard that requires approval or check mode, mirroring the Live-VM guard, and is not imported by `site.yml`.

**6. The controller is a Standard VM like any other.** It gets its own `ansible` account and key, generated locally, so it can manage itself.

**7. The controller is rebuilt in place and cloud-init creates `administrator` only.** The Stack changes to the cloud-init shape; the old state entry is removed, the old guest is destroyed, and the new one is created with the same VM ID, MAC and address. The operator machine runs Terraform and Ansible for this one step. Afterwards the controller holds the repository, the Terraform state and the private variables, copied from the operator machine. Alternative: build alongside and cut over. Rejected by the owner, and the node has little space for a second copy.

## Risks / Trade-offs

- [In-place rebuild destroys the only copy of the controller] → Take a `vzdump` first if the cluster share has room; always copy the keys and scripts to the operator machine and verify the copy.
- [Controller compromise exposes every `ansible` key] → Per-guest keys limit reuse, not exposure; accept, and keep the controller off the internet. An external key store is out of scope.
- [Key access is not privilege] → Guests reached through a personal account still need a sudo password to create `ansible`; the run asks for it and never stores it.
- [A bad key replacement locks a guest out] → `force: false`; the verification play logs in as `ansible` with sudo before the run counts as done, and `administrator` stays untouched as the fallback.
- [Powered-off guests] → Skipped and reported, not failed; a later run picks them up.

## Migration Plan

1. Back up the controller's keys and scripts to the operator machine; verify the copy.
2. Operator machine: Terraform for the controller Stack (cloud-init, `administrator` plus operator public key); Ansible baseline; install Terraform, Ansible and the repository; copy state and private variables.
3. Test the access play on the guests where `administrator` already has passwordless sudo (the controller itself and the test guests). Verify: login as `ansible` with its own key, `sudo -n true`, a guest's key is rejected by every other guest, a second run changes nothing.
4. After step 3 passes, run it on the remaining guests, using the per-guest personal keys held in the operator's key folder for first access and a sudo password supplied at run time.
5. Record the outcome in `docs/ansible.md` and the recovery runbook.

Rollback: before the controller destroy, restore from the backup; after it, rebuild from the Stack. For guests, delete `ansible` and its sudoers drop-in; `administrator` is never removed.

## Open Questions

- Whether the per-guest keys are also copied, encrypted, to the operator machine for storage (deferred to a later change).
