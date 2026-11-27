# Infrastructure Repository Starter

Infrastructure-as-code and docs for a two-node Proxmox homelab and AWS. Committed files carry placeholders only; real environment details live in gitignored files (see Safety notes).

## Repository layout

- `docs/` — architecture, inventory, security, backup, recovery, and operational documentation.
- `ansible/` — inventory, playbooks, and reusable roles for configuration management.
- `terraform/aws/` — Terraform configuration for AWS resources.
- `services/` — service-specific notes and configuration templates.

## Getting started

1. Document hosts, networks, storage, services, and dependencies in `docs/`.
2. Copy `ansible/inventory/hosts.example.yml` to a local inventory file and replace example values.
3. Keep credentials out of Git. Real values live only in gitignored files (`.env`, `*.tfvars`, `inventory/hosts.yml`, `host_vars/*.yml`, `docs/private/`), each with a committed `.example`. Secrets are never committed, even encrypted.
4. Review Terraform plans before applying changes. Keep state files and credentials out of Git.
5. Test automation against a non-production target first.

## Safety notes

- Enable the hooks once per clone: `git config core.hooksPath .githooks` (needs `gitleaks`). They scan staged changes and commit messages; CI scans full history.

- All example addresses and values are placeholders.
- Never commit passwords, API tokens, private keys, `.tfstate` files, or generated secrets.
- Back up configuration and state securely, and document restore procedures.

## Documentation

Write documentation in the same change as the code. Committed docs use placeholders only.

| If you change | Update |
|---|---|
| A Stack, module or guest size | `docs/proxmox-inventory.md`, `docs/homelab-vm-shapes.md` |
| An Ansible role, group or play | `docs/ansible.md` |
| A port, firewall rule or exposure | `docs/security.md`, `docs/service-catalog.md` |
| Rebuild order or a data location | `docs/recovery-runbook.md` |
| A service runbook | `docs/hermes-agent.md` or `docs/dsh-stack.md` |
| A tool, or how you use one | `docs/guides/Guide-<Tool>.md` (one guide per tool; start at `Guide-Start-Here.md`) |

### Obsidian vault

The Obsidian vault `Projects/Infrastructure` explains the repository. The repository stays the source of truth.

1. Run the export from the repository root after any change to the estate:
   `OBSIDIAN_DIR="<vault>/Projects/Infrastructure" python3 scripts/obsidian-export.py`
2. Check that `Deployed/Current-Deployment.md` shows the new state.
3. Update the hand-written notes that the change affects: `Architecture/`, `Codebase/`, `Deployed/Known-Issues.md`.
4. Add or update the note in `Decisions/` when you finish an OpenSpec change.

The export rewrites only `Deployed/VM-List.md`, `Deployed/DNS-Records.md`, `Deployed/Current-Deployment.md`, `Reference/` and `Guides/`. It never reads
`docs/private/`. Run it on the home network or over Tailscale: it refuses to write anything when Proxmox is unreachable.
`VM-List.md` (every guest with VM ID, local IP and Tailscale IP), `DNS-Records.md` (DNS names and IPs) and
`Current-Deployment.md` (the guests plus logins and tokens) are the only notes that hold live values. The export script refuses to write them inside this repository. Every other note and every committed file uses placeholders only:
no IP addresses, MACs, VM IDs, tokens or passwords. Name a secret by its file and variable.
The vault never holds the contents of a private SSH key, only its file path.

