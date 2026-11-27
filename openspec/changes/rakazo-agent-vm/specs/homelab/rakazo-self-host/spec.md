# Spec Delta

## Purpose

Defines self-hosted Rakazo on the agent guest as a Compose project this repository owns: which images run, what secrets must exist, how the web origin is published without opening a port, and what happens to bot data across upgrades.

## ADDED Requirements

### Requirement: Rakazo runs as a managed Compose project
The guest SHALL run Rakazo from published multi-arch images (application, Postgres, sandbox supervisor) as a Compose project under the services root, with the image tag taken from configuration rather than an assumed `latest`.

#### Scenario: Stack is up after configuration
- **WHEN** the Role's playbook completes on a fresh guest
- **THEN** the application, Postgres and supervisor containers are running and the web origin answers on its loopback port

#### Scenario: Re-running changes nothing
- **WHEN** the same playbook runs again with no variable change
- **THEN** it reports no changed tasks and leaves the running stack intact

### Requirement: Required secrets exist once and are never committed
Every secret Rakazo needs at startup (database owner and app passwords, auth secret, encryption key, screen proxy secret, supervisor token) SHALL be generated once, stored in gitignored variables or the project's mode-0600 env file, and preserved on later runs.

#### Scenario: Secrets survive a rerun
- **WHEN** configuration runs a second time after the first generated them
- **THEN** the existing values are kept unchanged and stored credentials remain decryptable

#### Scenario: Missing supervisor token fails closed
- **WHEN** the sandbox supervisor token is empty
- **THEN** startup fails with an error naming that variable instead of starting an unprotected stack

#### Scenario: No secret in committed files
- **WHEN** the repository is scanned for secrets
- **THEN** only `.example` placeholders appear for Rakazo values

### Requirement: The web origin matches the tunnel hostname
The deployment SHALL bind its web service to loopback and SHALL set every public-origin setting (auth URL, web origin, API URL, host) from one declared tunnel hostname.

#### Scenario: Origin equals the declared tunnel
- **WHEN** configuration completes with a declared tunnel hostname
- **THEN** all four origin settings resolve to that HTTPS hostname and sign-in through the browser session works over it

#### Scenario: No public listener
- **WHEN** the guest's listening sockets are listed
- **THEN** the Rakazo web port is bound to loopback only, with no inbound rule for it on any network interface

### Requirement: Bot computers run with restricted egress by default
Bot computer containers SHALL start with restricted egress so they can reach the public internet but not the Docker host, the LAN or link-local metadata endpoints; reaching LAN services requires an explicit opt-in that also removes the host rules.

#### Scenario: Ruleset present, supervisor starts restricted
- **WHEN** the host egress ruleset is installed before the first bot computer starts
- **THEN** the supervisor confirms the rules and starts computers in restricted mode

#### Scenario: Host firewall does not undo Docker rules
- **WHEN** the guest's host firewall is enabled or reloaded after the egress ruleset is installed
- **THEN** the container egress drops are still present and computers still start restricted

#### Scenario: LAN access is a deliberate change
- **WHEN** an operator wants bot computers to reach a LAN service or internal proxy
- **THEN** configuration requires an explicit variable, states that the host ruleset must be removed, and records the resulting open-egress mode

### Requirement: Bot data survives upgrades
Upgrading SHALL replace images without deleting the database volume, bot homes or audit log; destroying that data requires an explicitly confirmed destructive action.

#### Scenario: Upgrade keeps data
- **WHEN** the image tag variable is raised and configuration reruns
- **THEN** new images are running and the existing database volume, bot files and audit log are unchanged

#### Scenario: Data reset needs confirmation
- **WHEN** a run would delete volumes holding Postgres data or bot homes
- **THEN** it is refused unless the operator confirms explicitly

### Requirement: Signup grants no server administration rights
Registering the first user SHALL make that user the deployment owner and SHALL NOT give the web application any right to administer the host.

#### Scenario: First registered user becomes owner
- **WHEN** a fresh deployment receives its first signup
- **THEN** that account is the owner, and no host-administration capability is granted by signing up
