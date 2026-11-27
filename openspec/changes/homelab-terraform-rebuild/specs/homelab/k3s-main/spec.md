# Spec Delta

## Purpose

Defines the three-node k3s-main cluster as a single Terraform Stack so that it can be rebuilt blank, with the node count, placement and replacement of the old nodes stated explicitly.

## ADDED Requirements

### Requirement: Three nodes, one per Proxmox node
The k3s-main Stack SHALL declare one control-plane node and two workers, each on a different Proxmox node, all cloned from that node's Golden image template.

#### Scenario: Node placement
- **WHEN** the Stack is planned
- **THEN** it declares exactly one control-plane node and two workers on three distinct Proxmox nodes

#### Scenario: Template present on every host
- **WHEN** a node is chosen for a k3s node
- **THEN** a Golden image template exists on that node before the plan is applied

### Requirement: Old nodes are replaced alongside
The new nodes SHALL be created next to the currently running k3s nodes and verified before the old nodes are removed. The old Terraform state SHALL be archived outside the repository first, and removal SHALL wait for explicit owner confirmation.

#### Scenario: New nodes verified first
- **WHEN** the new nodes exist
- **THEN** each has been checked for its hostname, admin user, address and gateway before any old node is removed

#### Scenario: Removal needs confirmation
- **WHEN** the old k3s nodes are about to be removed
- **THEN** the removal waits for explicit owner confirmation

#### Scenario: Old state kept
- **WHEN** the new Stack is applied
- **THEN** the previous state file has been archived outside the repository

### Requirement: Cloud-init identity is explicit
Each k3s node SHALL declare its admin user, static address and gateway from gitignored variables, and SHALL NOT carry a password in committed files.

#### Scenario: Node boots with identity
- **WHEN** a k3s node is created
- **THEN** it comes up with the configured admin user and static address

#### Scenario: No credentials committed
- **WHEN** committed Stack files are scanned
- **THEN** no password, key or token appears

### Requirement: k3s is installed and joined by Ansible
Terraform SHALL create the nodes with cloud-init identity only. Installing k3s on the control plane and joining the workers SHALL be done by Ansible, using a join token supplied from a gitignored source and never from a committed file.

#### Scenario: Nodes are blank after Terraform
- **WHEN** the Stack has been applied
- **THEN** the nodes are reachable with the admin user and no k3s is installed

#### Scenario: Workers join
- **WHEN** the Ansible k3s roles are applied
- **THEN** the control plane and both workers report as ready, and the token never appears in a committed file
