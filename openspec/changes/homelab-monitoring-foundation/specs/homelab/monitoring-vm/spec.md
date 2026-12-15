# Spec Delta

## Purpose

Defines the dedicated monitoring guest on the second Proxmox node and the k3s shutdown that frees the memory it needs, so the monitor survives the failure of the node that runs most services.

## ADDED Requirements

### Requirement: k3s-control-01 is stopped through Terraform before the monitoring guest exists
The `k3s-main` Stack SHALL set `started = false` and `on_boot = false` for `k3s-control-01`. The guest MUST NOT be stopped only through the Proxmox UI, because the next plan would start it again and a node reboot would restart it.

#### Scenario: Plan stops one guest in place
- **WHEN** the `k3s-main` Stack is planned after the edit
- **THEN** the plan shows one in-place change to `k3s-control-01` and nothing is destroyed

#### Scenario: No drift after apply
- **WHEN** `terraform plan -detailed-exitcode` runs in `k3s-main` after apply
- **THEN** it exits 0 and the guest is stopped with start at boot off

### Requirement: The monitoring guest is a new Standard VM on the second node
`monitoring-01` SHALL be one new guest cloned through `vm-cloudinit` on the second node from that node's Golden image, with 2 cores, 2048 MB and 32 GB. It MUST NOT change any existing guest.

#### Scenario: Plan is additive
- **WHEN** the `monitoring` Stack is planned
- **THEN** the plan adds exactly one guest on the second node and every other Stack plans clean

#### Scenario: Placement is apart from coreservices
- **WHEN** the guest is running
- **THEN** it runs on a different node from the coreservices guest

### Requirement: Memory headroom is checked before creation
The creation step SHALL read the second node's free memory and refuse to create the guest when less than 2.5 GiB is free, so the node keeps at least about 0.5 GiB after the 2 GiB guest starts.

#### Scenario: Not enough memory
- **WHEN** the precheck finds less than 2.5 GiB free on the second node
- **THEN** no guest is created and the operator is told how much is free and which running guests hold memory

#### Scenario: Enough memory after k3s is stopped
- **WHEN** k3s-control-01 is stopped and the precheck runs
- **THEN** the precheck passes and creation may continue

### Requirement: Identity comes from gitignored inputs
VM ID, MAC, address, gateway, DNS servers, SSH keys, node name and template ID SHALL come from the Stack's gitignored `terraform.tfvars`. Committed files SHALL hold placeholders only.

#### Scenario: Committed files hold no real identity
- **WHEN** the repository is scanned for VM IDs, MACs and addresses
- **THEN** only placeholder values appear for this guest

### Requirement: The monitoring guest is managed by Ansible like other new guests
The inventory generator SHALL emit the guest in a `monitoring` group. Baseline, Docker and `compose_services` with the `observability` project SHALL run on it. It SHALL NOT be a Live VM.

#### Scenario: Inventory lists the guest
- **WHEN** `generate.py` runs after apply, or the host is added by hand on the controller
- **THEN** `hosts.yml` has the guest in the `monitoring` group and nowhere else

#### Scenario: Second run is idempotent
- **WHEN** `site.yml --limit monitoring` runs twice
- **THEN** the second run reports no changed task

### Requirement: Destruction is scoped
Destroying the monitoring guest SHALL remove only this Stack's guest and state, and SHALL leave every monitored guest untouched apart from exporters that then go unread.

#### Scenario: Destroy touches one guest
- **WHEN** `terraform destroy` runs in the `monitoring` Stack
- **THEN** only `monitoring-01` is removed and every other Stack still plans clean
