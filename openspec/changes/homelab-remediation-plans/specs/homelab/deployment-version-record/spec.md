# Spec Delta

## Purpose

Records which exact image every container ran at each deploy, so a rollback plan can name the version to return to and redeploy it through Ansible.

## ADDED Requirements

### Requirement: Every Compose deploy records image digests before and after
Each `compose_services` deploy SHALL write a record on the controller for each host and project with the time, the playbook run, and for every container its service name, image reference and resolved digest, both before and after the deploy.

#### Scenario: Floating tag resolved
- **WHEN** a project using `jellyfin/jellyfin` without a tag is deployed
- **THEN** the record holds the digest that was running before and the digest running after

#### Scenario: No change
- **WHEN** a deploy changes no image
- **THEN** a record is still written and shows identical before and after digests

### Requirement: Records are kept, bounded and private
The controller SHALL keep at least the last 10 records per host and project in a gitignored directory. Records MUST NOT contain environment values or secrets.

#### Scenario: Old records pruned
- **WHEN** an eleventh record is written for a project
- **THEN** the oldest record for that project is removed

#### Scenario: No secrets
- **WHEN** a record is scanned with `gitleaks`
- **THEN** no secret is found

### Requirement: A project can be redeployed from a record
`compose_services` SHALL accept a pin that maps each service of a project to a recorded digest and SHALL deploy that project with those images. Without a pin, deploys MUST behave as before.

#### Scenario: Pinned redeploy
- **WHEN** the project is deployed with a pin taken from an earlier record
- **THEN** every container runs the pinned digest and a new record shows it

#### Scenario: Unpinned deploy unchanged
- **WHEN** no pin is given
- **THEN** the rendered Compose file is identical to the one rendered before this change

### Requirement: A pin is visible until removed
While a project runs pinned, the catalog view and the daily digest SHALL show it as pinned with the record it came from, so a temporary rollback does not become permanent by accident.

#### Scenario: Pinned project listed
- **WHEN** a project has run pinned for more than a day
- **THEN** the daily digest lists it as pinned with the record time
