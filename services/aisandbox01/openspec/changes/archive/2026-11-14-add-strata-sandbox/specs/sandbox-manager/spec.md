## REMOVED Requirements

### Requirement: Fixed sandbox registry
**Reason**: the deployment gains a fifth sandbox (`SB5 Strata`); the requirement is replaced by "Five-sandbox registry".
**Migration**: none for clients; the manager reads the same registry file, which now lists SB5.

## ADDED Requirements

### Requirement: Five-sandbox registry
The manager SHALL recognise exactly the sandbox identifiers `SB1`, `SB2`, `SB3`, `SB4` and `SB5`. The registry SHALL come from deployment configuration, and no API SHALL add, remove or create sandboxes.

#### Scenario: Listing returns the five sandboxes
- **WHEN** an authenticated client requests the sandbox list
- **THEN** the response contains exactly SB1–SB5, each with its name, purpose and current health

#### Scenario: Unknown identifier is rejected
- **WHEN** an authenticated client submits a task, health check, file read or transfer naming `SB6`, `sb1` or any other unregistered identifier
- **THEN** the manager rejects the request with error code `unknown_sandbox`, performs no action, and records the rejection in the audit log
