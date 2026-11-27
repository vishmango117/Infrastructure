# Spec Delta

## Purpose

Defines Hermes Agent as a managed Compose service on the dedicated guest: pinned image, persistent state, declared model and provider, authenticated dashboard, optional API server, and idempotent configuration.

## ADDED Requirements

### Requirement: Hermes runs as a managed Compose service from a pinned image
The guest SHALL run `nousresearch/hermes-agent` as one Compose service with `gateway run`, using an image tag from configuration rather than an assumed `latest`; the service SHALL start after Docker and restart on failure or host reboot.

#### Scenario: Service is up after configuration
- **WHEN** the Ansible deployment role completes on a fresh guest
- **THEN** `docker compose ps` shows the Hermes service running and the gateway answers

#### Scenario: Re-running changes nothing
- **WHEN** the same role runs again with no variable change
- **THEN** the second run reports no changed tasks and leaves the running service intact

### Requirement: State lives in one persistent directory
Hermes SHALL mount a host directory at `/opt/data` and keep config, secrets, sessions, skills and memories there. The directory SHALL be owned by the admin user, and the container SHALL run with matching `HERMES_UID` and `HERMES_GID` so state remains readable and writable on the host.

#### Scenario: State survives restart and image update
- **WHEN** the container is restarted or the image is replaced
- **THEN** previous sessions, skills and config are still present in `/srv/services/hermes/data`

#### Scenario: Reconfiguration preserves state
- **WHEN** the deployment role runs twice
- **THEN** it does not delete the data directory or reset existing sessions

#### Scenario: Secrets are owner-only
- **WHEN** the `.env` file in the data directory is inspected
- **THEN** it is mode 0600 and owned by the admin user

### Requirement: Model and provider are declared, not interactive
The deployment SHALL configure the model, provider, base URL and API key from declared variables before starting the gateway, without an interactive setup wizard. The declared model MUST have at least 64,000 tokens of context; configuration SHALL fail clearly when the key is missing or the model is below that minimum.

#### Scenario: First turn works
- **WHEN** the deployment completes with a valid provider key and model
- **THEN** a chat or API-server turn returns a response from the declared model

#### Scenario: Missing credential fails clearly
- **WHEN** the provider API key is absent or still equals its placeholder
- **THEN** configuration stops and names the missing variable instead of starting a gateway that cannot answer

#### Scenario: Undersized model is rejected
- **WHEN** the declared model has less than 64,000 tokens of context
- **THEN** configuration or verification reports that minimum and does not claim a working deployment

### Requirement: Dashboard access is authenticated
The dashboard SHALL be enabled, published on the guest's LAN address, and protected by the bundled username/password provider using `HERMES_DASHBOARD_BASIC_AUTH_USERNAME`, `HERMES_DASHBOARD_BASIC_AUTH_PASSWORD` and a restart-stable `HERMES_DASHBOARD_BASIC_AUTH_SECRET`. An unauthenticated request MUST NOT reach application content.

#### Scenario: Gate is engaged
- **WHEN** `curl -s http://<guest>:9119/api/status` is read
- **THEN** it reports `auth_required: true` and lists `basic` among the auth providers

#### Scenario: Unauthenticated request is refused
- **WHEN** a client requests the dashboard without the configured username and password
- **THEN** it receives the login page or refusal, not the dashboard content

#### Scenario: Authenticated request succeeds
- **WHEN** a client signs in with the declared username and password
- **THEN** the dashboard loads and the chat tab can start a session

### Requirement: API server is optional and off by default
The OpenAI-compatible API server SHALL be disabled unless explicitly enabled with `API_SERVER_ENABLED`, `API_SERVER_HOST` and an `API_SERVER_KEY` of at least 8 characters. When enabled, it SHALL be bound and firewalled deliberately, never unauthenticated.

#### Scenario: Default deployment has no API listener
- **WHEN** the default variables are used
- **THEN** no API-server port is published and no firewall rule opens one

#### Scenario: Enabling without a key fails
- **WHEN** `API_SERVER_ENABLED` is set but `API_SERVER_KEY` is empty or too short
- **THEN** configuration refuses to start the API server and names the key requirement

#### Scenario: Enabled API server is authenticated
- **WHEN** the API server is enabled with a declared key
- **THEN** requests without that bearer token are refused

### Requirement: No public internet exposure is created
The dashboard SHALL be reachable only on the guest's LAN address through the host firewall, and the deployment SHALL NOT publish it through a tunnel, reverse proxy or public DNS path.

#### Scenario: Listener audit is LAN-only
- **WHEN** the guest's listening ports and firewall rules are audited
- **THEN** only the declared dashboard port is published and allowed from the LAN; no public endpoint or tunnel exists

#### Scenario: Public exposure is not claimed
- **WHEN** a request is made from outside the LAN
- **THEN** the dashboard is not reachable, and the runbook states that public access is out of scope for this change

### Requirement: Upgrades are deliberate and data is backed up
The deployment SHALL not update the image automatically. A version change SHALL be an explicit configuration step, and the data directory SHALL be backed up before an upgrade or destructive reset.

#### Scenario: Upgrade keeps data
- **WHEN** the image tag is raised and the service is recreated
- **THEN** sessions, skills, config and credentials in `/srv/services/hermes/data` remain readable

#### Scenario: Reset is explicit
- **WHEN** a destructive reset of the data directory is requested
- **THEN** it requires an explicit operator action and a backup, not a routine re-run
