# Spec Delta

## Purpose

Defines the new small Standard VM `ai-sandbox-03`: Terraform creates one cloud-init guest from the Golden image, identity comes from private inputs, and the guest is additive to every existing guest.

## ADDED Requirements

### Requirement: The guest is a new Standard VM
`ai-sandbox-03` SHALL be created as one new Standard VM cloned through `vm-cloudinit`. It MUST NOT replace or reconfigure `ai-sandbox`, `ai-sandbox-01`, `ai-sandbox-02` or any other existing guest.

#### Scenario: Plan is additive
- **WHEN** the new Stack is planned
- **THEN** the plan adds exactly one guest and reports no change to any other Stack's guest

#### Scenario: Existing guests stay unchanged
- **WHEN** the new Stack is applied
- **THEN** every existing guest keeps its VM ID, MAC and power state, and its own Stack still plans clean

### Requirement: The guest clones the Golden image on its own node
The guest SHALL clone from the Golden image template on the node it runs on. Cloud-init SHALL create the `administrator` account and the static IPv4 address.

#### Scenario: Clone succeeds on the declared node
- **WHEN** the node name and template VM ID match the target node
- **THEN** the guest boots, and SSH with the Role key reaches `administrator` on the static address

#### Scenario: Wrong template fails before creation
- **WHEN** the template VM ID belongs to another node or does not exist
- **THEN** plan or apply fails before it creates a guest

### Requirement: Identity comes from gitignored inputs and size is the medium Profile
VM ID, MAC, static address, gateway, DNS servers, SSH keys, node name and template ID SHALL come from the Stack's gitignored `terraform.tfvars`. Committed files SHALL hold placeholders only. The guest SHALL use the `medium` Profile (2 cores, 4096 MB, 32 GB).

#### Scenario: Committed files hold no real identity
- **WHEN** the repository is scanned for VM IDs, MACs and addresses
- **THEN** only `.example` placeholders appear for this guest

#### Scenario: Plan matches the Profile
- **WHEN** the Stack is planned
- **THEN** the guest has 2 cores, 4096 MB memory and a 32 GB boot disk

### Requirement: Inventory and plays are scoped to this guest
The inventory generator SHALL emit the guest as `ai_sandbox_03` in the `ai_sandbox` group. The Docker, Tailscale and Rakazo plays SHALL run on this host only. The DSH and Hermes roles SHALL NOT run on it.

#### Scenario: Inventory lists the guest
- **WHEN** `ansible/inventory/generate.py` runs after apply
- **THEN** `hosts.yml` has `ai_sandbox_03` in `ai_sandbox` with its address, node and VM ID

#### Scenario: Other roles skip the guest
- **WHEN** `site.yml` runs for `ai_sandbox_03`
- **THEN** Baseline, Docker, Tailscale and Rakazo run, and `dsh_stack` and `hermes_agent` are skipped by hostname

#### Scenario: Live VM guard applies
- **WHEN** a real run targets `ai_sandbox_03` without `live_apply=true`
- **THEN** the guard refuses it, because the guest shares the `ai_sandbox` group

### Requirement: Destruction is scoped
Destroying the guest SHALL remove only this Stack's guest and state.

#### Scenario: Destroy touches one guest
- **WHEN** `terraform destroy` runs in the `ai-sandbox-03` Stack
- **THEN** only `ai-sandbox-03` is removed and every other Stack still plans clean
