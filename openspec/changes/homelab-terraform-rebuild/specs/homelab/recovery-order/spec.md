# Spec Delta

## Purpose

Documents the order in which the Homelab is rebuilt after a total loss, naming each Role's Terraform Stack and Ansible playbook, and the preparation steps that must exist beforehand, so recovery is a checklist rather than a rediscovery.

## ADDED Requirements

### Requirement: Recovery order is defined
The repository SHALL contain a recovery runbook ordering the rebuild: Proxmox nodes, then Golden image templates, then the NAS (restored under its own runbook, outside this change), then firewall and dns, then the controller, then every other Role.

#### Scenario: Dependencies respected
- **WHEN** the runbook is followed from a total loss
- **THEN** each Role is rebuilt only after the Roles it depends on are available

#### Scenario: Each step names its Stack and playbook
- **WHEN** a runbook step rebuilds a Role
- **THEN** it names the Terraform Stack to apply, the Ansible playbook to run afterwards, and any manual steps that precede them

### Requirement: Manual steps are explicit
The runbook SHALL list every step Terraform cannot do: installing Proxmox, running the firewall installer once and creating its API key, and any Windows install. NAS recovery is covered by its own runbook.

#### Scenario: Appliance guests
- **WHEN** the firewall must be rebuilt
- **THEN** the runbook says Terraform creates the shell, the installer and API key are manual, and Ansible applies the configuration

### Requirement: The firewall is rebuilt from the repository
The firewall SHALL be recreated from a Terraform Stack plus an Ansible role that applies its configuration through the firewall's API, so recovery does not depend on a configuration export.

#### Scenario: Rebuild the firewall
- **WHEN** the firewall must be rebuilt
- **THEN** the runbook lists the Stack, the one-time installer and API key steps, and the Ansible playbook that restores the configuration

#### Scenario: Not placed in the path by default
- **WHEN** the firewall is first built
- **THEN** its LAN interface is disconnected and it provides no DHCP or gateway service until the owner decides on a network design

### Requirement: Pre-import safety steps are done
Before any import, the runbook's preparation list SHALL be complete: a manual backup taken of each protected Live VM (coreservices and both dns).

#### Scenario: Preparation incomplete
- **WHEN** a preparation item is not done
- **THEN** imports do not begin

### Requirement: Current limits are stated
The runbook SHALL state that no resilient backups exist, that VM-level restore is not available, and that guest data comes from the NAS, git and the services' own exports.

#### Scenario: Reader checks guarantees
- **WHEN** a reader looks for what the runbook can restore
- **THEN** it lists data sources and states that VM-level restore needs the deferred backup phase

### Requirement: Deferred phases are recorded
The repository SHALL record the deferred phases: a backup VM or device, the NAS change (Stack, rebuild runbook and CORE to SCALE migration), convergence of the older shape onto cloud-init, an optional Windows template, and applying Baseline for real to Live VMs.

#### Scenario: Phase list present
- **WHEN** the recovery documentation is read
- **THEN** each deferred phase is listed with the reason it was deferred

### Requirement: Credentials are rotated after imports
The Proxmox API token used for imports SHALL be replaced with a new token once imports are verified, and the new token SHALL be stored only in gitignored files.

#### Scenario: Old token revoked
- **WHEN** imports have been verified
- **THEN** the token used during imports is deleted and a new one is in use
