# Spec Delta

## Purpose

Defines the Ansible layer that configures what runs inside every Standard VM Role, so a rebuilt guest reaches its working state from the repository after Terraform creates it, and defines how that layer is applied safely to existing guests.

## ADDED Requirements

### Requirement: Every Standard VM Role has a playbook
Each Standard VM Role SHALL map to an Ansible playbook that applies Baseline, then the Role's Installation, then the Role's compose services. The Windows guest is excluded. The firewall is configured by its own role through the firewall's API.

#### Scenario: Role maps to roles
- **WHEN** a Standard VM Role is looked up in the site playbook
- **THEN** it lists its Baseline, Installation and service roles in that order

#### Scenario: Windows excluded
- **WHEN** the Windows guest is looked up
- **THEN** it has no playbook and the documentation says its install is manual

#### Scenario: Firewall configured through its API
- **WHEN** the firewall role is applied to an installed firewall
- **THEN** interfaces, services and rules come from the repository, secrets come from gitignored variables, and a second run reports no changes

### Requirement: Baseline is idempotent
The Baseline role SHALL set up updates, common packages, the admin user with its keys, key-only SSH, a host firewall and fail2ban, and a second run on the same guest SHALL report no changes.

#### Scenario: First run on a blank guest
- **WHEN** Baseline is run on a newly created guest
- **THEN** the admin user can log in with its key and password login is refused

#### Scenario: Second run
- **WHEN** Baseline is run again immediately
- **THEN** Ansible reports zero changed tasks

### Requirement: Installation matches the Role
Each Role SHALL receive only its Installation: Docker for container hosts, k3s server or agent for k3s-main, media mounts where a Role reads a Media share, and RustDesk for remote-access.

#### Scenario: Container host
- **WHEN** a Role with services is configured
- **THEN** Docker and Compose are installed and the admin user can run them

#### Scenario: k3s node
- **WHEN** the k3s roles are applied
- **THEN** the control plane and both workers report as ready

### Requirement: Services come from the repository
Each Role's compose projects SHALL be deployed from compose files kept in the repository, with environment values taken from gitignored env files that have committed `.example` versions.

#### Scenario: Deploy a project
- **WHEN** a Role's compose project is deployed
- **THEN** the files come from the repository and the env values from a gitignored file

#### Scenario: No secret in the repository
- **WHEN** the secret scan runs over the Ansible files
- **THEN** it reports no findings

### Requirement: The inventory is generated and private
The inventory SHALL be produced from the Stacks into a gitignored file with one group per Role, and SHALL NOT be committed. A committed example SHALL show its shape.

#### Scenario: Inventory covers every Role
- **WHEN** the inventory is generated
- **THEN** every Standard VM Role has a group containing its guests

#### Scenario: Not tracked
- **WHEN** `git status` is run after generating the inventory
- **THEN** the generated file does not appear

### Requirement: Live VMs are protected
Ansible SHALL be applied to a Live VM only in check mode with a diff, one VM at a time, and first against a throwaway copy. It SHALL NOT reset the host firewall on a Live VM. Applying changes for real to a Live VM SHALL need separate owner approval.

#### Scenario: Copy first
- **WHEN** a role is to be tried on a Live VM
- **THEN** it is first run against a copy of that VM in check mode with a diff

#### Scenario: Differences found
- **WHEN** check mode shows a difference from the Live VM
- **THEN** the role is corrected to describe the guest, and the guest is not changed

### Requirement: Roles describe what runs today
Each Role's definition SHALL reproduce what the Live VM runs today, taken from the private snapshot of its compose files, users and packages.

#### Scenario: Role matches snapshot
- **WHEN** a Role is checked against its snapshot
- **THEN** any difference is recorded as intended or fixed in the role

### Requirement: The full rebuild is documented
The repository SHALL document the end-to-end rebuild of a Standard VM Role: Terraform Stack, then inventory generation, then the Role's playbook, then data restore, and SHALL state that Ansible does not restore data.

#### Scenario: Reader rebuilds a Role
- **WHEN** a reader follows the documentation for one Role
- **THEN** each command is given in order, with the data-restore step marked as separate
