# Spec Delta

## Purpose

Defines the dedicated Standard VM Role for Hermes Agent: Terraform creates one cloud-init guest from the Golden image, identity and sizing come from private inputs, and the guest is additive rather than a replacement for an existing Live VM.

## ADDED Requirements

### Requirement: The Role is a new Standard VM, not a reused guest
The `hermes_agent` Role SHALL be created as one new Standard VM cloned through `vm-cloudinit`; it MUST NOT replace or reconfigure an existing Live VM such as `ai-sandbox`, `coreservices` or `dev-sandbox`.

#### Scenario: Plan is additive
- **WHEN** the new Stack is planned
- **THEN** the plan proposes exactly one guest to add and reports no changes to any other Stack's guest

#### Scenario: Existing guests stay unchanged
- **WHEN** the new Stack is applied
- **THEN** every existing guest keeps its VM ID, MAC and power state, and its own Stack still plans clean

### Requirement: The guest is cloned from the Golden image on its own node
The guest SHALL clone from the Golden image template on the node it runs on; the template VM ID and node name MUST match that node, and the guest SHALL receive the admin user and static address from cloud-init.

#### Scenario: Clone succeeds on the declared node
- **WHEN** the node name and template VM ID are correct for the target node
- **THEN** the guest boots from the Golden image and cloud-init creates the `administrator` account and static IPv4 address

#### Scenario: Wrong template fails before creation
- **WHEN** the template VM ID points at another node or does not exist
- **THEN** `terraform plan` or apply fails before creating a guest, rather than creating an unmanaged VM

### Requirement: Identity and sizing come from gitignored inputs
VM ID, MAC address, static IPv4 address, gateway, DNS servers, SSH public keys, node name and Golden image template ID SHALL come from the Stack's gitignored `terraform.tfvars`; committed files MUST contain only placeholders. Sizing SHALL be declared explicitly in the Stack (4 cores, 8192 MB memory, 32 GB boot disk), because the owner sized this guest above the `medium` Profile.

#### Scenario: Committed files carry no real identity
- **WHEN** the repository is scanned for VM IDs, MACs and addresses
- **THEN** only `.example` placeholders appear for this Role

#### Scenario: Plan matches the declared sizing
- **WHEN** the Stack is planned
- **THEN** the guest is created with 4 cores, 8192 MB memory and a 32 GB boot disk

### Requirement: Inventory and lifecycle are scoped to this Role
The inventory generator SHALL emit the guest as `ai_sandbox_02` inside the `ai_sandbox` group (no `hermes_agent` group), the plays that touch it SHALL be scoped by hostname so the DSH stack never runs on it, and destruction SHALL remove only this Stack's guest and its state.

#### Scenario: Inventory lists the new guest
- **WHEN** `ansible/inventory/generate.py` runs after the Stack is applied
- **THEN** the generated `hosts.yml` contains `ai_sandbox_02` in the `ai_sandbox` group with the guest's address, node and VM ID

#### Scenario: Only the Hermes roles target the guest
- **WHEN** `site.yml` is run for `ai_sandbox_02`
- **THEN** Baseline, Docker and the `hermes_agent` role run, and `dsh_stack` is skipped by its hostname condition

#### Scenario: Live VM guard applies
- **WHEN** a real run targets `ai_sandbox_02` without `live_apply=true`
- **THEN** the guard refuses it, because the guest shares the Live `ai_sandbox` group

#### Scenario: Destroy is scoped
- **WHEN** `terraform destroy` runs in the `ai-sandbox-02` Stack
- **THEN** only this guest is removed and other Stacks remain intact
