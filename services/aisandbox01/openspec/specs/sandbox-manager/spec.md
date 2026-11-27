# sandbox-manager Specification

## Purpose

Provides the only path for dispatching work into sandboxes: a fixed SB1–SB4 registry behind a narrow authenticated API, with health-gated dispatch, immutable task-to-sandbox binding and a complete audit trail, without exposing container-runtime control.

## Requirements

### Requirement: Client authentication
Every manager API request SHALL require a valid client bearer token. Requests without a valid token SHALL be rejected without revealing sandbox state.

#### Scenario: Missing token is rejected
- **WHEN** a request without a valid bearer token reaches any API endpoint
- **THEN** the manager responds with an authentication error and records the denial

### Requirement: No container-runtime control
The manager SHALL NOT hold a container-runtime socket or API credential. Its API SHALL NOT expose image, container, volume or network operations.

#### Scenario: Manager has no runtime socket
- **WHEN** the manager container's mounts and environment are inspected
- **THEN** no Docker or Podman socket or runtime API credential is present

### Requirement: Health-gated dispatch
Before dispatching a task, the manager SHALL check the target sandbox's health. If the check fails, the manager SHALL refuse the task with error code `sandbox_unavailable` and SHALL NOT dispatch it anywhere else.

#### Scenario: Stopped sandbox refuses dispatch
- **WHEN** SB3 has been stopped by the operator and a client submits a task to SB3
- **THEN** the manager responds `sandbox_unavailable` naming SB3, no task runs in any sandbox, and the failure is in the audit log

### Requirement: Task submission and immutable binding
A client SHALL submit a task by naming one sandbox. The task carries an argv command, an optional working directory relative to `/workspace`, optional stdin and a timeout. The manager SHALL return a task ID bound to that sandbox for the task's whole life. No API SHALL move a task to another sandbox.

#### Scenario: Task runs in the named sandbox
- **WHEN** a client submits `["sh","-c","hostname; id -u; pwd"]` to SB2
- **THEN** the task ID's result reports SB2's hostname, the sandbox's non-root UID and a working directory under `/workspace`

#### Scenario: Working directory outside the workspace is rejected
- **WHEN** a client submits a task with working directory `../etc` or an absolute path outside `/workspace`
- **THEN** the manager rejects it with error code `path_outside_workspace` and records an access denial

### Requirement: Task status, results and cancellation
For a task ID, the manager SHALL report:
- the status: `running`, `succeeded`, `failed`, `timed_out`, `cancelled` or `lost`;
- the exit code;
- stdout and stderr, each capped at 1 MiB with a truncation flag.

The manager SHALL let a client cancel a running task.

#### Scenario: Completed task result
- **WHEN** a task exits with code 3 after writing to stdout
- **THEN** its status is `failed` with exit code 3 and the captured stdout

#### Scenario: Timeout terminates the task
- **WHEN** a task exceeds its timeout
- **THEN** its whole process group is terminated and its status is `timed_out`

#### Scenario: Cancellation
- **WHEN** a client cancels a running task
- **THEN** its process group is terminated and its status becomes `cancelled`

#### Scenario: Sandbox restarted mid-task
- **WHEN** the sandbox running a task restarts before the task finishes
- **THEN** the task's status becomes `lost`

### Requirement: Per-sandbox command policy
Each registry entry SHALL declare a command policy: either `any` or an allowlist of exact executable paths. In allowlist mode, the manager SHALL reject a task whose `argv[0]` is not listed, with error code `command_not_allowed`.

#### Scenario: Allowlisted sandbox rejects other commands
- **WHEN** a sandbox is configured with allowlist `["/opt/allowed/tool"]` and a client submits `["sh","-c","id"]` to it
- **THEN** the manager rejects the task with `command_not_allowed` and records the denial

### Requirement: Bounded workspace file retrieval
The manager SHALL let a client read a file from a named sandbox's workspace by relative path, up to a configured size limit. Paths that resolve outside `/workspace`, including through symlinks, SHALL be rejected.

#### Scenario: File is returned
- **WHEN** a client requests `results/out.txt` from SB3 and the file exists within the size limit
- **THEN** the manager returns its exact bytes

#### Scenario: Traversal is denied
- **WHEN** a client requests `../../etc/passwd`, or a workspace symlink pointing outside `/workspace`
- **THEN** the manager rejects it with `path_outside_workspace` and records an access denial

### Requirement: Operator-only restart
Restarting a sandbox SHALL be available only through the operator CLI inside the manager container, not through the client API. A restart SHALL cause the sandbox to restart and preserve its workspace.

#### Scenario: Operator restarts a sandbox
- **WHEN** the operator runs the restart command for SB1
- **THEN** SB1 restarts, becomes healthy again, its workspace content is unchanged, and the restart is audited

#### Scenario: Client cannot restart
- **WHEN** a client with the client token tries to restart a sandbox through the HTTP API
- **THEN** no such operation exists and the sandbox keeps running

### Requirement: Audit log
The manager SHALL append a structured record for every task submission, final result, rejection, authentication failure, access denial, file read, transfer event and restart. Each record SHALL include the timestamp, sandbox ID, task or transfer ID, caller-supplied session identifier when present, and outcome. The log SHALL persist across restarts and rotate by size.

#### Scenario: Dispatch is recorded with sandbox identity
- **WHEN** a client submits a task to SB4 with session identifier `s-123`
- **THEN** the audit log contains a submission record and a completion record naming SB4, the task ID and `s-123`

#### Scenario: Audit log survives restart
- **WHEN** the manager container is recreated
- **THEN** previously written audit records are still present

### Requirement: Five-sandbox registry
The manager SHALL recognise exactly the sandbox identifiers `SB1`, `SB2`, `SB3`, `SB4` and `SB5`. The registry SHALL come from deployment configuration, and no API SHALL add, remove or create sandboxes.

#### Scenario: Listing returns the five sandboxes
- **WHEN** an authenticated client requests the sandbox list
- **THEN** the response contains exactly SB1–SB5, each with its name, purpose and current health

#### Scenario: Unknown identifier is rejected
- **WHEN** an authenticated client submits a task, health check, file read or transfer naming `SB6`, `sb1` or any other unregistered identifier
- **THEN** the manager rejects the request with error code `unknown_sandbox`, performs no action, and records the rejection in the audit log
