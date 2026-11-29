# Spec Delta

## Purpose

Defines self-hosted Rakazo on `ai-sandbox-03` as a Compose project this repository owns, reachable from the LAN and the tailnet only: images, secrets, origins, listeners, bot egress, sign-up control and data retention.

## ADDED Requirements

### Requirement: Rakazo runs as a managed Compose project
The guest SHALL run Rakazo from the published multi-arch images (application, worker, web, Postgres, sandbox supervisor) as one Compose project under the services root. The image tag SHALL come from a variable and SHALL NOT be an assumed `latest`.

#### Scenario: Stack is up after configuration
- **WHEN** the playbook completes on a fresh guest
- **THEN** all Rakazo containers run and the web service answers on the LAN origin

#### Scenario: Rerun changes nothing
- **WHEN** the same playbook runs again with no variable change
- **THEN** it reports no changed task and the running stack stays intact

#### Scenario: Old Docker engine fails loudly
- **WHEN** the Docker Engine is older than version 26
- **THEN** the role fails with a message that names the required version

### Requirement: Startup secrets exist once and are never committed
The six startup secrets (database owner password, database app password, auth secret, encryption key, screen proxy secret, supervisor token) SHALL come from gitignored variables and SHALL stay the same on every run. A value that is empty or equals its placeholder MUST stop the role by name.

#### Scenario: Placeholder stops the role
- **WHEN** a secret still equals `replace-me`
- **THEN** the role fails and names that variable before it starts any container

#### Scenario: Rerun keeps credentials readable
- **WHEN** configuration runs again after the first run
- **THEN** every secret is unchanged and stored model credentials stay decryptable

#### Scenario: No secret in committed files
- **WHEN** the repository is scanned for secrets
- **THEN** only `.example` placeholders appear for Rakazo and Tailscale values

### Requirement: The web port listens on the LAN address only
The web service SHALL publish port 5173 on the guest's LAN address. It MUST NOT publish on all interfaces, because Docker-published ports bypass the host firewall.

#### Scenario: Listener is scoped
- **WHEN** the listening sockets of the guest are listed
- **THEN** port 5173 is bound to the LAN address and not to `0.0.0.0` or a public address

#### Scenario: Other ports stay closed
- **WHEN** the guest is scanned from another LAN host
- **THEN** only SSH and port 5173 answer, and the API, database and supervisor ports do not

### Requirement: One canonical tailnet origin and one LAN origin both sign in
The auth URL, web origin, API URL and host SHALL come from the tailnet HTTPS name. The LAN address SHALL be a listed extra origin and an allowed host.

#### Scenario: Sign-in over the tailnet name
- **WHEN** the owner opens the tailnet HTTPS name from a device on the tailnet
- **THEN** the sign-in page loads and a session starts

#### Scenario: Sign-in over the LAN address
- **WHEN** the owner opens the LAN address from a LAN device
- **THEN** sign-in succeeds and the page does not return `INVALID_ORIGIN`

#### Scenario: Unlisted address is refused
- **WHEN** a client uses an address that is not a configured origin
- **THEN** Rakazo refuses the sign-in

### Requirement: Registration is a switch and needs no email
The deployment SHALL control web registration with one variable that defaults to off. The deployment SHALL leave the sign-up allowlist empty, because an allowlist needs email delivery that this deployment does not have. With the switch off, the owner account SHALL be created on the guest with the upstream bootstrap command.

#### Scenario: Registration on
- **WHEN** the switch is on and a client registers through the web interface at the tailnet origin
- **THEN** an account is created and can sign in

#### Scenario: Registration off
- **WHEN** the switch is off and a client tries to register through the web interface
- **THEN** registration is refused and existing accounts still sign in

#### Scenario: Owner is created privately
- **WHEN** the operator runs the bootstrap command with an email and a password of at least 16 characters
- **THEN** a verified account with a personal workspace exists and can sign in at the tailnet origin

#### Scenario: Sign-up grants no host rights
- **WHEN** the owner account is created
- **THEN** no right to administer the guest is granted by the web application

### Requirement: Bot computers start with restricted egress
Bot computer containers SHALL start in restricted egress mode. They SHALL reach the public internet. They SHALL NOT reach the Docker host, the LAN or link-local metadata addresses. Open egress requires an explicit variable.

#### Scenario: Ruleset present before the first bot starts
- **WHEN** the egress ruleset is installed before the first bot computer starts
- **THEN** the supervisor confirms the rules and starts computers in restricted mode

#### Scenario: Host firewall does not undo the rules
- **WHEN** the host firewall is reloaded or the guest reboots
- **THEN** the container egress drops are still present

#### Scenario: Bot cannot reach the LAN
- **WHEN** a bot computer tries to reach a LAN address
- **THEN** the connection fails

#### Scenario: Open egress is deliberate
- **WHEN** the owner wants a bot to reach a LAN service
- **THEN** the role requires an explicit variable and records that the ruleset is removed

### Requirement: Data survives upgrades
An upgrade SHALL replace images without deleting the database volume, the bot homes, the audit log or the generated secrets. Deleting that data SHALL need an explicitly confirmed action.

#### Scenario: Upgrade keeps data
- **WHEN** the image tag variable changes and the role runs again
- **THEN** the new images run and the database, bot files and audit log are unchanged

#### Scenario: Reset needs confirmation
- **WHEN** a run would delete a volume that holds Postgres data or bot homes
- **THEN** the run is refused unless the owner confirms
