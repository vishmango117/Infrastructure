# Spec Delta

## Purpose

Defines the `ai-sandbox` Role as a guest that can be rebuilt from code: a cloud-init VM on the Homelab cluster, with its identity supplied by private variables and its hand-built predecessor retired only after the replacement is proven.

## ADDED Requirements

### Requirement: Rebuildable cloud-init guest
The `ai-sandbox` Role SHALL be declared as a cloud-init Standard VM cloned from the Golden image on its node. Committed Terraform SHALL contain no VM ID, MAC address, or IP address, and a plan against the private variables SHALL propose exactly one guest to create with no changes to any other guest.

#### Scenario: Plan creates exactly one guest
- **WHEN** `terraform plan` runs in the Role's Stack with its private variables
- **THEN** the plan proposes one cloud-init VM to add and no changes to any existing guest

#### Scenario: Missing private identity fails
- **WHEN** the Stack is planned without a VM ID, MAC address, or node name
- **THEN** the plan fails rather than inventing a value

### Requirement: Guest identity is fixed by configuration
The guest SHALL receive its hostname, administrative user, SSH key and static address from configuration, and SHALL come up reachable by SSH with the guest agent reporting.

#### Scenario: Reachable after provisioning
- **WHEN** the new guest has booted
- **THEN** the administrative account can log in with its configured key at the configured address

#### Scenario: Inventory matches the guest
- **WHEN** the generated inventory is compared with the guest
- **THEN** the hostname, address and Role group match

### Requirement: Old guest is retired only on approval
Creating the replacement SHALL NOT modify or destroy the existing imported `ai-sandbox` guest. Its retirement SHALL require the replacement's verification evidence plus an explicit approval.

#### Scenario: Creation leaves the old guest alone
- **WHEN** the replacement is created and configured
- **THEN** the pre-existing guest is still present and unchanged

#### Scenario: Retirement needs evidence and approval
- **WHEN** the old guest is destroyed
- **THEN** the replacement's verification has passed and the approval is recorded
