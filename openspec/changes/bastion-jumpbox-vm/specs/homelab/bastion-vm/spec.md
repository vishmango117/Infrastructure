# Spec Delta

## Purpose

Defines the jumpbox as a new small Standard VM on the second Proxmox node: Terraform creates one cloud-init guest from the Golden image on that node, identity comes from private inputs, and the guest is additive to every existing guest.

## ADDED Requirements

### Requirement: The jumpbox is a new Standard VM on the second node
The jumpbox SHALL be one new Standard VM cloned through `vm-cloudinit` on node the second node from that node's Golden image template, using the `small` Profile. It MUST NOT replace or reconfigure any existing guest, including the stopped `JumpBox` guest of the `remote-access` Stack.

#### Scenario: Plan is additive
- **WHEN** the new Stack is planned
- **THEN** the plan adds exactly one guest on the second node and reports no change to any other Stack's guest

#### Scenario: Wrong node or template fails before creation
- **WHEN** the template VM ID belongs to another node or does not exist
- **THEN** plan or apply fails before it creates a guest

#### Scenario: Profile matches
- **WHEN** the Stack is planned
- **THEN** the guest has the cores, memory and disk of the `small` Profile

### Requirement: Identity comes from gitignored inputs
VM ID, MAC, address, gateway, DNS servers, SSH keys, node name and template ID SHALL come from the Stack's gitignored `terraform.tfvars`. Committed files SHALL hold placeholders only.

#### Scenario: Committed files hold no real identity
- **WHEN** the repository is scanned for VM IDs, MACs and addresses
- **THEN** only `.example` placeholders appear for this guest

### Requirement: Inventory and plays are scoped to the jumpbox
The inventory generator SHALL emit the guest in a `bastion` group. The `bastion` and `tailscale` plays SHALL run on this group only. No other role SHALL run on it except Baseline.

#### Scenario: Inventory lists the guest
- **WHEN** `ansible/inventory/generate.py` runs after apply
- **THEN** `hosts.yml` has the guest in `bastion` with its address, node and VM ID

#### Scenario: Other roles skip the guest
- **WHEN** `site.yml` runs for the `bastion` group
- **THEN** Baseline, Tailscale and `bastion` run, and Docker and every service role are skipped

### Requirement: The jumpbox is not a Live VM
The jumpbox SHALL be a new guest that the repository built, so a real run SHALL NOT need `live_apply`.

#### Scenario: Real run is allowed
- **WHEN** `site.yml` runs for the jumpbox without `live_apply`
- **THEN** the Live VM guard does not stop it

### Requirement: Destruction is scoped
Destroying the jumpbox SHALL remove only this Stack's guest and state.

#### Scenario: Destroy touches one guest
- **WHEN** `terraform destroy` runs in the `bastion` Stack
- **THEN** only the jumpbox is removed and every other Stack still plans clean
