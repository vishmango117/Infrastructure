# Spec Delta

## Purpose

Defines the reusable Terraform modules that describe a Homelab guest by Role, Profile and hardware shape, so any guest can be declared, imported or rebuilt without copying configuration.

## ADDED Requirements

### Requirement: Every guest is described by a module shape
The Homelab Terraform layer SHALL provide one module shape for each hardware shape in use: the older hand-built shape, the cloud-init shape, and an Appliance shape for vendor-OS guests.

#### Scenario: Guest maps to exactly one shape
- **WHEN** a guest is added to a Stack
- **THEN** it uses exactly one of the older, cloud-init or Appliance module shapes

#### Scenario: Both generations coexist
- **WHEN** Stacks for an older-shape guest and a cloud-init guest are both planned
- **THEN** neither shape is converted into the other and each plans without changes

### Requirement: Modules accept a Profile
A module SHALL size a guest from a named Profile (cores, memory, disk) and SHALL allow explicit overrides so an imported guest can match its live values exactly.

#### Scenario: New guest uses a Profile
- **WHEN** a new Standard VM is declared with a Profile name
- **THEN** its cores, memory and disk size come from that Profile

#### Scenario: Imported guest overrides the Profile
- **WHEN** a Live VM's values differ from every Profile
- **THEN** the Stack supplies explicit overrides and the plan shows no changes

### Requirement: Modules carry through live-only settings
A module SHALL expose the settings that must match a Live VM for a zero-change import: CPU type, guest agent, start-on-boot, balloon, MAC address, disk I/O thread, and the network interface firewall flag. It SHALL NOT set read-only identifiers such as the SMBIOS UUID or VM generation ID.

#### Scenario: Zero-change import
- **WHEN** a Live VM is imported using its recorded settings
- **THEN** the plan reports no changes

#### Scenario: Read-only identifiers
- **WHEN** a module is applied to a guest
- **THEN** it does not declare SMBIOS or VM generation identifiers

### Requirement: Modules do not hold secrets or real values
Module and Stack files committed to the repository SHALL contain no real addresses, MACs, VM IDs, disk serials, tokens or keys. Real values SHALL be supplied from gitignored `*.tfvars` files, each with a committed `.example`.

#### Scenario: Committed files are clean
- **WHEN** the repository's secret scan runs on the Homelab Terraform files
- **THEN** it reports no findings

#### Scenario: Example variables exist
- **WHEN** a Stack requires real values
- **THEN** a committed `.example` file lists each variable with placeholders

### Requirement: One Stack per Role with its own state
Each Role SHALL have its own Stack with its own local, gitignored state, so applying one Role cannot change another.

#### Scenario: Independent apply
- **WHEN** a Stack is planned or applied
- **THEN** only the guests declared in that Stack are read or changed
