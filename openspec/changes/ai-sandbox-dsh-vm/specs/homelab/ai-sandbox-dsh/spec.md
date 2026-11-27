# Spec Delta

## Purpose

Defines the DSH multi-sandbox stack as an Installation of the `ai-sandbox` Role: the verified local configuration, deployed and kept running on a Homelab guest with freshly generated keys and credentials.

## ADDED Requirements

### Requirement: Same configuration as the verified local stack
The guest SHALL run the stack from the same Compose files used on the local host, including the SSO overlay (Keycloak, oauth2-proxy, token-gate), with environment values supplied per deployment. No divergent Compose file SHALL be introduced.

#### Scenario: Project brings up every service
- **WHEN** the project is started on the guest
- **THEN** the sandboxes, manager, DSH, egress proxy, Keycloak, oauth2-proxy and token-gate are all created

#### Scenario: Two services still differ only by environment
- **WHEN** a Compose file is compared with the local one
- **THEN** differences are limited to environment values and bind addresses

### Requirement: Keys and credentials are generated per deployment
The rollout SHALL create the Role's SSH keypair and authorized keys, fresh SSH host keys, and every stack secret on the host. Secrets SHALL be readable only by the deployment account and SHALL NOT appear in Git, images, or command output. Re-running the installation SHALL keep existing secrets rather than rotate them silently.

#### Scenario: Fresh deployment has unique secrets
- **WHEN** the stack is installed for the first time on the guest
- **THEN** every secret is newly generated and stored under the credentials directory with owner-only permissions

#### Scenario: Re-run preserves secrets
- **WHEN** the installation runs again against an existing deployment
- **THEN** existing secrets are kept and the stack restarts with them

#### Scenario: Nothing secret is committed
- **WHEN** the repository and images are searched for the generated values
- **THEN** none is found

### Requirement: The stack survives a reboot
The deployment SHALL start the Compose project automatically after the guest boots, with the same data volumes, and SHALL leave a stopped stack stopped when it was stopped deliberately.

#### Scenario: Reboot restores the stack
- **WHEN** the guest reboots
- **THEN** the project's services are running again without manual intervention

#### Scenario: Deliberate disable is respected
- **WHEN** the deployment is deliberately disabled and the guest reboots
- **THEN** it remains down

### Requirement: Deployment is verified by the stack's own checks
The rollout SHALL NOT report success until service health, the sandbox manager acceptance suites, and the SSO browser flow pass on the guest. Any failing check SHALL fail the rollout with the failing output.

#### Scenario: Health is required
- **WHEN** any expected service is not healthy
- **THEN** the rollout fails and names it

#### Scenario: Suites run on the guest
- **WHEN** the acceptance suites run on the guest against the deployed stack
- **THEN** they pass with the same results as the local host

#### Scenario: SSO login works from the LAN
- **WHEN** a browser on the LAN opens the configured SSO entry point
- **THEN** signing in with the generated account lands in the DSH interface

### Requirement: Exposure is limited to the LAN
The SSO entry SHALL be bound to the guest's configured LAN address and the DSH listener SHALL remain unpublished. The rollout SHALL NOT expose the stack to the public internet or open a host port for DSH.

#### Scenario: DSH has no host port
- **WHEN** published ports are inspected on the guest
- **THEN** no port serves the DSH listener

#### Scenario: Only the LAN address answers
- **WHEN** the SSO entry point is opened from outside the LAN
- **THEN** it is unreachable

### Requirement: Upgrade and rollback preserve data
Re-deploying the stack at a new pinned version SHALL retain volumes and the credential store, and a rollback to the previous version SHALL use the same mechanism.

#### Scenario: Redeploy keeps sessions and workspaces
- **WHEN** the stack is redeployed at the same or a new version
- **THEN** workspaces and the manager state are still present

#### Scenario: Rollback is a redeploy
- **WHEN** the previous version is redeployed after a failure
- **THEN** the stack returns to service without regenerating credentials
