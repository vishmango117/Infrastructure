# Spec Delta

## Purpose

Defines how the agent turns an investigated incident into a remediation plan that the owner approves before anything changes, with rules set by the service's class and criticality, and how an approved plan is carried out, verified and recorded.

## ADDED Requirements

### Requirement: Every service has a class
Each catalog entry SHALL carry a class: `stateless` (no data of its own), `stateful` (data in volumes, no schema migrations), `stateful-db` (a database that releases migrate) or `infrastructure` (Proxmox nodes, NAS, PBS, DNS, controller, bastion, monitoring).

#### Scenario: Class missing
- **WHEN** the catalog is validated with an entry that has no class
- **THEN** validation fails naming the entry

### Requirement: Nothing changes without an approved plan
The agent MUST NOT change any guest, container, service, DNS record, firewall rule or repository file to remediate an incident unless the owner has approved a plan that lists that change. This applies at every tier.

#### Scenario: Tier 1 still waits
- **WHEN** a tier 1 service is down and a plan is ready
- **THEN** the agent sends the plan and takes no action until the owner approves it

#### Scenario: No answer
- **WHEN** the owner has not answered a plan
- **THEN** nothing is executed and the incident stays open

### Requirement: A plan states what, why, risk and how to back out
Each plan SHALL have an id and state: the incident it answers, service, tier, class, cause and evidence, numbered steps with the exact command or playbook for each, expected downtime, risk, how success is verified, and back-out steps. A plan MUST NOT include addresses, VM IDs or secrets.

#### Scenario: Complete plan
- **WHEN** a plan is sent to the owner
- **THEN** it contains every listed field

### Requirement: Approval is explicit and names the plan
Approval SHALL be an owner message that names the plan id. Approval of one plan MUST NOT cover another plan, a changed plan or a later incident. A changed plan SHALL get a new id.

#### Scenario: Plan changed after approval
- **WHEN** the agent needs a step that was not in the approved plan
- **THEN** it stops, sends a revised plan with a new id and waits

### Requirement: Class rules limit what a plan may propose
For a `stateless` or `stateful` service, the steps the agent executes SHALL be limited to restarts, pinned redeploys from a recorded digest and re-runs of the service's Ansible role. A plan for a `stateful-db` service MUST NOT propose an image downgrade without restoring the data from before the upgrade, and SHALL name the backup it restores from. A plan for an `infrastructure` service SHALL list owner steps only.

#### Scenario: Database-backed rollback
- **WHEN** Immich fails after an image update
- **THEN** the plan pairs the older image with a restore of the database from a named backup taken before the update, or proposes a forward fix

#### Scenario: Infrastructure
- **WHEN** a Proxmox node needs a change
- **THEN** the plan lists the steps for the owner and the agent executes none of them

### Requirement: Redundant pairs keep one member up
A plan that touches one member of a redundant pair, such as the DNS resolvers, SHALL check the other member is healthy first and MUST NOT take both down at the same time.

#### Scenario: Other resolver unhealthy
- **WHEN** a plan would restart DNS-01 while DNS-02 is down
- **THEN** the plan says the pair has no healthy member and asks the owner to choose

### Requirement: Plan urgency follows the tier
A plan for a tier 1 incident SHALL be sent with the investigation report. A plan for tier 2 SHALL be sent within the investigation window. Tier 3 plans SHALL be offered in the daily digest.

#### Scenario: Tier 3 offered in digest
- **WHEN** a tier 3 service has a ready plan
- **THEN** the plan appears in the next daily digest and is not pushed earlier

### Requirement: Approved plans run through the controller and are verified
An approved plan SHALL be executed only through the controller's Ansible with the plan id recorded in the run. After the last step the service's health check SHALL be read; the plan succeeds only when the check reports the expected state.

#### Scenario: Verified success
- **WHEN** the last step finishes and the probe reports up
- **THEN** the agent reports success and closes the incident when its alerts resolve

#### Scenario: Verification fails
- **WHEN** the probe still fails after the last step
- **THEN** the agent stops, reports the failure and runs back-out steps only if the approved plan listed them

### Requirement: Every plan and its outcome is recorded
Each plan, its approval or rejection, its execution and its outcome SHALL be appended to the vault's `Deployed/Status-Log.md`. A live change that leaves the running state different from the repository SHALL be recorded as drift with a follow-up item on the Homelab board.

#### Scenario: Pinned rollback leaves drift
- **WHEN** an approved plan redeploys a project pinned to an older digest
- **THEN** the Status-Log records the drift and a board item is opened to fix forward or pin in the repository
