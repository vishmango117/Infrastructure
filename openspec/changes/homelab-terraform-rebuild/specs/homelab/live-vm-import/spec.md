# Spec Delta

## Purpose

Brings every Live VM under Terraform without changing it, and gives a safe, repeatable procedure for doing so, so the whole estate can later be rebuilt from code.

## ADDED Requirements

### Requirement: Every guest has a Stack
Every Homelab guest SHALL be declared in a Stack, including the Roles coreservices, gameservices, dns, media, remote-access, finance, controller, firewall, windows-desktop, data-platform, dev-sandbox and k3s-main. The nas Role is excluded and handled by a separate change. Templates are covered by the Golden image Stack.

#### Scenario: No unmanaged guest
- **WHEN** the live guest list is compared with the Stacks
- **THEN** every guest appears in exactly one Stack

#### Scenario: New guest appears
- **WHEN** a guest exists that no Stack declares
- **THEN** the comparison reports it as unmanaged

### Requirement: Imports are zero-change
Importing a Live VM SHALL end with a plan that reports no changes before the import is accepted.

#### Scenario: Clean import
- **WHEN** a Live VM is imported into its Stack
- **THEN** `terraform plan` reports no changes

#### Scenario: Tested on a copy first
- **WHEN** a Live VM is to be imported
- **THEN** the same Stack is first imported against a throwaway copy of that VM and plans with no changes before the live guest is imported

#### Scenario: Drift found
- **WHEN** the plan reports a difference
- **THEN** the Stack is corrected to match the live VM, and the live VM is not changed to match the Stack

### Requirement: Imports follow the live-system rules
Before importing a Live VM, a fresh backup SHALL exist, the Proxmox console SHALL be available, a dry-run plan SHALL be reviewed, and only one VM SHALL be imported at a time.

#### Scenario: No backup
- **WHEN** a Live VM has no fresh backup
- **THEN** its import does not start

#### Scenario: One VM at a time
- **WHEN** several Live VMs are queued for import
- **THEN** each is imported and verified before the next begins

### Requirement: Stopped guests keep their state
Importing a guest SHALL NOT change its power state or start-on-boot setting unless a change explicitly records that decision.

#### Scenario: Stopped guest imported
- **WHEN** a stopped guest is imported
- **THEN** it remains stopped after the import

#### Scenario: Start-on-boot recorded
- **WHEN** a guest has start-on-boot disabled
- **THEN** the Stack records that value until a change alters it

### Requirement: Unfinished guests are modelled as found
A guest with an incomplete OS install SHALL be recorded in its Stack with its shape as found, and SHALL NOT be completed or modified by the import.

#### Scenario: Installer media still attached
- **WHEN** a guest still has installer media attached
- **THEN** the Stack records the attachment and the plan reports no changes

### Requirement: Estate inventory stays current
The public inventory SHALL list every Role by kind and management method, and the private Masterlist SHALL be refreshed from the Proxmox API after imports.

#### Scenario: Role table updated
- **WHEN** all Stacks are imported
- **THEN** the public inventory shows every Role as managed by Terraform

#### Scenario: Masterlist refreshed
- **WHEN** imports finish
- **THEN** the private Masterlist matches a fresh API pull
