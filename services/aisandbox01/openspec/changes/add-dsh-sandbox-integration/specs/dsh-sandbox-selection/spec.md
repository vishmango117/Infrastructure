# Spec Delta

## Purpose

Lets the operator choose which sandbox a DSH session executes in, guarantees the agent cannot change or escape that choice, and surfaces dispatch results and failures to the operator.

## ADDED Requirements

### Requirement: One selectable option per sandbox
DSH SHALL offer the operator exactly one session option per sandbox, labelled `SB1 General`, `SB2 Research`, `SB3 Development` and `SB4 Claude`. Each option SHALL be bound to its sandbox.

#### Scenario: Operator sees the four sandbox options
- **WHEN** the operator opens the session preset selector in the DSH web interface
- **THEN** SB1–SB4 are listed with their labels alongside the no-execution default

### Requirement: No execution without explicit selection
The default option for a new session SHALL expose no tool that executes commands, reads or writes files, or dispatches to a sandbox.

#### Scenario: Default session cannot execute
- **WHEN** the operator starts a session without choosing a sandbox and asks the agent to run a command
- **THEN** the agent has no execution tool available, and the manager audit log records no task for that session

### Requirement: Sandbox fixed by selection, not by the agent
In a sandbox-bound session, every command and file-access tool SHALL target only the bound sandbox. No tool SHALL accept a manager address, or a parameter choosing where commands run or files are read. The only sandbox-valued parameter allowed is a transfer request's destination, which waits for operator approval. The binding SHALL change only by explicit operator preset selection.

#### Scenario: Tool schemas cannot choose the execution sandbox
- **WHEN** the tool schemas visible to the agent in an `SB2` session are inspected
- **THEN** no command or file-access tool has a parameter naming a sandbox or manager endpoint, and the only sandbox-valued parameter is the transfer destination

#### Scenario: Agent cannot redirect execution
- **WHEN** an agent in an `SB2` session is instructed to run a command in SB3
- **THEN** any command it runs executes in SB2, and the audit log shows only SB2 tasks for that session

### Requirement: No local execution in DSH
No option available to the operator SHALL expose tools that run shell commands, access files, manage plugins or delegate to external agents inside the DSH container. All execution SHALL go through the manager.

#### Scenario: Composed configuration contains no local execution tools
- **WHEN** the DSH composed configuration is dumped from the running container
- **THEN** no preset available to the operator mounts local shell, terminal, filesystem, plugin-management or external-subagent tool rows

### Requirement: Dispatch and results
In a sandbox-bound session, the agent SHALL be able to run a command with an optional working directory and timeout, read a workspace file, check sandbox status, and request a transfer to another sandbox. Results SHALL include exit status and captured output.

#### Scenario: Command result returned to the session
- **WHEN** an agent in an `SB3` session runs `python3 --version`
- **THEN** the session shows the command's exit code 0 and its output from SB3

#### Scenario: Transfer request stays pending for the operator
- **WHEN** an agent in an `SB2` session requests transfer of a workspace file to SB1
- **THEN** the session reports a pending transfer ID, and no file reaches SB1 until the operator approves it in the manager CLI

### Requirement: Operator-visible failures
Manager errors SHALL be returned to the session as tool errors naming the sandbox and the manager error code. They SHALL NOT be retried in another sandbox.

#### Scenario: Stopped sandbox is reported
- **WHEN** SB1 is stopped and an agent in an `SB1` session runs a command
- **THEN** the tool result is an error stating that SB1 is unavailable (`sandbox_unavailable`), and no task runs in any other sandbox

### Requirement: Cancellation propagates
Cancelling a running dispatch in DSH SHALL cancel the corresponding manager task.

#### Scenario: Operator stops a long command
- **WHEN** the operator stops the agent while `sleep 300` runs in SB3
- **THEN** the manager task's status becomes `cancelled` and the process is no longer running in SB3

### Requirement: Selection recorded
Every manager request from DSH SHALL carry the DSH session identifier, so each audit record links session, sandbox and task. The DSH session log SHALL retain the selected preset.

#### Scenario: Audit links session to sandbox
- **WHEN** a session bound to SB4 dispatches a task
- **THEN** the manager audit log contains that task with sandbox SB4 and the session's identifier

### Requirement: DSH holds no container-runtime control
The DSH container SHALL have no container-runtime socket and SHALL NOT be attached to any sandbox network.

#### Scenario: DSH cannot reach sandboxes directly
- **WHEN** a connection is attempted from the DSH container to any sandbox's runner address
- **THEN** it fails, while the manager remains reachable
