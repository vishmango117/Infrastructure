# Spec Delta

## Purpose

Defines how the multi-sandbox deployment is installed, exposed, backed up, restored, upgraded and accepted on its production Ubuntu host without losing existing data or leaking credentials.

## ADDED Requirements

### Requirement: Pre-deployment inventory and backup
Before any deployment change on the host, a written inventory SHALL record the following:
- OS and kernel;
- Docker Engine and Compose versions;
- any existing DSH version, install method and home location;
- LM Studio's listening address, port and LM Link status;
- the GPU driver version.

Any existing DSH home and workspace SHALL be backed up and SHALL be shown to be restorable, without modifying the originals.

#### Scenario: Inventory exists before deployment
- **WHEN** the deployment is started on the Ubuntu host
- **THEN** `docs/host-inventory.md` already contains every listed item with observed values and the date collected

#### Scenario: Existing DSH is preserved
- **WHEN** an existing DSH home is found on the host
- **THEN** a backup archive and its checksum exist under `/opt/dsh/backups/pre-deploy/`, a test extraction matches the original file list, and the original home is unchanged

### Requirement: Credential storage on the host
Deployment secrets SHALL reside in a host directory accessible only to root and the operator account. They SHALL NOT reside in the application checkout.

#### Scenario: Secrets directory protected
- **WHEN** the secrets directory is inspected on the host
- **THEN** it is mode 0700, it is outside `/opt/dsh/app`, and `git status` in the checkout lists no secret files

### Requirement: Inference endpoint exposure
The LM Studio port SHALL accept connections only from the stack's egress subnet and the host itself. Connections from other hosts SHALL be refused.

#### Scenario: LAN access refused
- **WHEN** another machine on the network connects to the Ubuntu host on port 1234
- **THEN** the connection is refused or times out

#### Scenario: Stack access allowed
- **WHEN** DSH, or SB1 through the egress proxy, requests the LM Studio model list
- **THEN** the request succeeds

### Requirement: Web interface exposure
The only host port serving the web interface SHALL be the SSO proxy's HTTPS listener, reachable only from the operator-configured LAN and VPN source ranges and from the host itself. The DSH listener SHALL NOT be published on any host interface. The configured ranges SHALL live only in gitignored host configuration.

#### Scenario: LAN and VPN clients reach the proxy
- **WHEN** a client in a configured LAN range, or connected through the VPN, connects to the proxy's HTTPS port
- **THEN** the connection reaches the SSO gate

#### Scenario: Other sources refused
- **WHEN** a source outside the configured ranges connects to the proxy's HTTPS port
- **THEN** the connection is refused or times out

#### Scenario: No DSH port on the host
- **WHEN** the host's listening ports are inspected
- **THEN** no port serves the DSH listener

### Requirement: Backups exclude plaintext credentials
Backups SHALL include all workspace volumes, SB3 home, manager state and logs, the DSH home (sessions and profile), and the deployed release tag and environment file. Plaintext credentials SHALL NOT appear in ordinary backups. Credentials SHALL be backed up only as an encrypted archive when a recipient key is configured, and otherwise only as metadata (names and fingerprints).

#### Scenario: Backup content
- **WHEN** a backup is taken
- **THEN** the archive contains every listed volume and the release metadata, and searching it for each secret and stored provider key value finds nothing

#### Scenario: Encrypted credential backup
- **WHEN** a GPG recipient is configured and a backup is taken
- **THEN** an encrypted credentials archive exists that cannot be read without the recipient's private key

### Requirement: Restore reproduces the deployment
Restoring a backup onto the host SHALL reproduce workspace contents, SB3 toolchains, manager task and transfer history, audit logs, and DSH sessions and profile. After restore, the full acceptance suite SHALL pass.

#### Scenario: Full restore test
- **WHEN** marker files are written to every volume, a backup is taken, all stack volumes are deleted, and the backup is restored
- **THEN** every marker is present with identical checksums, earlier DSH sessions are listed in the web interface, and the acceptance suite passes

### Requirement: Bounded logs
Every service's container logs SHALL be size-rotated, and the manager audit log SHALL rotate by size, so total log storage has a fixed upper bound.

#### Scenario: Rotation configured
- **WHEN** the running containers' log configuration and the manager audit log settings are inspected
- **THEN** each has a maximum size and file count, and the documented upper bound is the sum of those limits

### Requirement: Upgrade and rollback procedure
A documented procedure SHALL describe how to upgrade to a new release tag and how to roll back to the previous one. It SHALL include a mandatory pre-upgrade backup, and SHALL include restoring the DSH home from that backup when the DSH version is rolled back.

#### Scenario: Rollback procedure covers DSH data formats
- **WHEN** the upgrade and rollback document is reviewed
- **THEN** it requires a backup before upgrade and states that rolling back DSH restores the pre-upgrade DSH home, because newer session formats are not readable by older releases

### Requirement: Acceptance gate on the production host
The deployment SHALL NOT be declared complete until every acceptance and security test from changes 1–4, including host-specific tests, passes on the Ubuntu host. The results SHALL be published in a security validation report.

#### Scenario: Report maps every handoff check
- **WHEN** `docs/security-validation.md` is reviewed
- **THEN** every item of handoff §9 Phase 6 and §10 maps to a named test, or a documented manual check, with a pass result on the Ubuntu host and the date run

#### Scenario: Failing test blocks completion
- **WHEN** any acceptance or security test fails on the Ubuntu host
- **THEN** the report records the failure and the deployment remains marked incomplete
