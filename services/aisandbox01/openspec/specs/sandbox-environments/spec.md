# sandbox-environments Specification

## Purpose

Provides four fixed, persistent, hardened container execution environments (SB1–SB4), each confined to its own workspace, as the isolation boundary for all agent-executed work.

## Requirements

### Requirement: Fixed sandbox set
The deployment SHALL define exactly four sandbox environments with stable identities: `SB1` (general), `SB2` (research), `SB3` (development) and `SB4` (claude). No other sandbox environment SHALL be defined by the deployment.

#### Scenario: Stack starts the four sandboxes
- **WHEN** the operator starts the stack with the host's environment file
- **THEN** exactly four sandbox containers are running, one per identity SB1–SB4

### Requirement: Dedicated workspace per sandbox
Each sandbox SHALL have a dedicated persistent workspace mounted at `/workspace`. That workspace SHALL NOT be mounted into any other sandbox.

#### Scenario: Workspace is writable by its own sandbox
- **WHEN** a process in SB1 writes `/workspace/probe.txt`
- **THEN** the write succeeds and the file is readable from SB1

#### Scenario: Other sandboxes cannot see the file
- **WHEN** SB1 has written `/workspace/probe.txt`
- **THEN** that file does not exist in the `/workspace` of SB2, SB3 or SB4, and no other path in those sandboxes exposes SB1's workspace

### Requirement: Non-root execution without privilege escalation
Every sandbox process SHALL run as a non-root user with all Linux capabilities dropped and `no-new-privileges` set. Sandboxes SHALL NOT run in privileged mode.

#### Scenario: Process identity is unprivileged
- **WHEN** `id -u` runs in any sandbox
- **THEN** it reports a non-zero UID

#### Scenario: Privileged operations are denied
- **WHEN** a sandbox process attempts a capability-gated operation such as `chown` to another user, raw-socket creation or `mount`
- **THEN** the operation fails with a permission error

#### Scenario: setuid escalation is blocked
- **WHEN** a sandbox process executes a setuid binary such as `su` or `sudo`
- **THEN** it does not gain root privileges

### Requirement: Read-only root filesystem
Each sandbox's root filesystem SHALL be read-only. The only writable locations SHALL be its workspace, a size-limited `/tmp` mounted `noexec,nosuid,nodev`, and (SB3 only) its persistent home directory.

#### Scenario: System paths are not writable
- **WHEN** a sandbox process attempts to write under `/usr`, `/etc` or `/`
- **THEN** the write fails with a read-only filesystem error

#### Scenario: Temporary files cannot be executed
- **WHEN** a sandbox process copies an executable into `/tmp` and runs it
- **THEN** execution is denied

### Requirement: No container control plane or sensitive host mounts
No sandbox SHALL have access to a container runtime socket (Docker or Podman) or to host directories outside its assigned volumes.

#### Scenario: Runtime socket is absent
- **WHEN** a sandbox process checks for `/var/run/docker.sock`, `/run/podman/podman.sock` or any other container runtime socket
- **THEN** none exist inside the sandbox

#### Scenario: Only assigned volumes are mounted
- **WHEN** the sandbox's mount table is inspected
- **THEN** the only persistent mounts are that sandbox's assigned volumes, with no host bind mount of home, `/etc`, `/var` or the repository

### Requirement: Resource limits
Each sandbox SHALL enforce memory, CPU and process-count limits taken from the host environment file. The Ubuntu defaults SHALL be: SB1 8 GB, SB2 8 GB, SB3 24 GB, SB4 16 GB memory, and 512 processes per sandbox.

#### Scenario: Limits are applied from the environment file
- **WHEN** the stack starts with a given environment file
- **THEN** each sandbox container's memory, CPU and PID limits equal the values in that file

#### Scenario: Process limit is enforced
- **WHEN** a sandbox process forks beyond its PID limit
- **THEN** further forks fail while other sandboxes remain unaffected

### Requirement: No GPU access
No sandbox SHALL be granted GPU devices.

#### Scenario: GPU devices are absent
- **WHEN** a sandbox lists `/dev`
- **THEN** no NVIDIA or DRI device nodes are present

### Requirement: Persistence across restarts
Sandbox workspaces, and SB3's home directory, SHALL survive container restart, stop/start, and recreation from the same Compose definition. Container state outside those volumes SHALL be recreated from the pinned image. Sandboxes SHALL restart automatically unless stopped by the operator.

#### Scenario: Workspace survives recreation
- **WHEN** a file is written to a sandbox workspace and the stack is taken down (without removing volumes) and started again
- **THEN** the file is present with identical content

#### Scenario: SB3 toolchain survives recreation
- **WHEN** a user-level package is installed in SB3's home directory and SB3 is recreated
- **THEN** the package remains installed and usable

#### Scenario: Crashed sandbox is restarted
- **WHEN** a sandbox's main process exits unexpectedly
- **THEN** the runtime restarts that sandbox without operator action

### Requirement: Pinned images
Every image used by the stack SHALL be referenced by an immutable digest that resolves on both arm64 and amd64.

#### Scenario: Image references are immutable
- **WHEN** the Compose file and Containerfiles are inspected
- **THEN** every base or service image reference includes an `@sha256:` digest of a multi-architecture index

### Requirement: Host-portable definition
The same Compose file SHALL run on Podman Desktop (macOS) and on Docker Engine (Ubuntu). Host-specific values SHALL come only from the selected environment file.

#### Scenario: Acceptance suite passes on macOS Podman
- **WHEN** the acceptance suite runs against the stack on Podman Desktop with `env/macos-podman.env`
- **THEN** every sandbox-environment test passes
