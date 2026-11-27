# Terraform - Homelab

One Stack per Role under `stacks/`, each with its own local, gitignored state. Reusable guest shapes live in `modules/`.

- Real values (API endpoint, token, addresses, MACs, IDs, disk serials) go in a gitignored `terraform.tfvars` per Stack. Copy `terraform.tfvars.example` and fill it in.
- `stacks/_template` is the starting point for a new Stack; copy it, do not apply it.
- Run `terraform fmt`, `terraform validate` and review `terraform plan` before any apply.
- Imports must end in a plan with no changes. Never apply a plan that modifies a Live VM during an import.
