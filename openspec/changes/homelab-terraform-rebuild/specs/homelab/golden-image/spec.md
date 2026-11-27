# Spec Delta

## Purpose

Ensures a Golden image template is available on every Proxmox node, since clones cannot cross nodes with per-node storage, so cloud-init guests can be built on any node.

## ADDED Requirements

### Requirement: A template exists on every node
The Homelab SHALL have a Golden image template on each of the three nodes, because VM storage is per node and clones cannot cross nodes.

#### Scenario: Node without a template
- **WHEN** a node has no Golden image template
- **THEN** the template Stack creates one so guests can be cloned on that node

#### Scenario: Existing templates untouched
- **WHEN** the template Stack is planned against nodes that already have a template
- **THEN** the plan does not recreate or alter those templates

### Requirement: Template settings are consistent
Each Golden image template SHALL enable the guest agent, SHALL use a normal console, and SHALL carry no leftover unused disks.

#### Scenario: Clone reports its address
- **WHEN** a guest is cloned from a Golden image template and started
- **THEN** the guest agent reports its address to the Proxmox API

#### Scenario: Cleaned template
- **WHEN** a template is inspected
- **THEN** it has no unused disk entries and no serial console set as its display

### Requirement: Image origin is documented
The Golden image's source and version SHALL be recorded in the repository, and the installer or cloud image file SHALL be kept on the node that builds it.

#### Scenario: Rebuild from documentation
- **WHEN** a template must be rebuilt on a new node
- **THEN** the documented source and version identify the exact image to use
