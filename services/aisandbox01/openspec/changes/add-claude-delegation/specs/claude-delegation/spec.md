# Spec Delta

## Purpose

Delegates explicitly specified tasks from DSH to a Claude Agent SDK session that runs only inside SB4, with fixed tool and file scope, confined credentials, bounded runtime and a well-defined result handoff.

## ADDED Requirements

### Requirement: Explicit delegation entry point
SB4 SHALL expose exactly one delegation entry point. It accepts one task as JSON (`task` text, optional `max_turns`) and returns one JSON result containing a status, a final answer or failure category, the run ID and the output directory. Every delegation SHALL start a fresh Claude session with no continuation of earlier runs.

#### Scenario: Successful delegation
- **WHEN** a valid task is delegated and Claude completes it
- **THEN** the result has status `completed`, Claude's final answer, a run ID, and output directory `/workspace/outbox/<run-id>/`

#### Scenario: Malformed input
- **WHEN** the entry point receives invalid JSON or an empty `task`
- **THEN** it returns status `error` with category `invalid_task` without contacting Anthropic

### Requirement: SB4 runs only the delegation entry point
The manager SHALL reject any SB4 task whose command is not the delegation entry point.

#### Scenario: Arbitrary command in SB4 is refused
- **WHEN** a client submits `["sh","-c","cat /run/secrets/anthropic-api-key"]` to SB4
- **THEN** the manager rejects it with `command_not_allowed`, and the denial is audited

### Requirement: Fixed tool scope
Delegated sessions SHALL run unattended with a fixed allowlist of Claude tools from configuration. The default allowlist SHALL be file read, write, edit and search, plus shell. Web fetch and web search SHALL be disabled. Permission prompts SHALL be denied, not waited on, and project or user Claude settings SHALL NOT widen the allowlist.

#### Scenario: Disallowed tool is not available
- **WHEN** a delegated task asks Claude to fetch a web page
- **THEN** no web tool is used, and the run completes or reports the limitation without hanging

#### Scenario: Workspace settings cannot widen tools
- **WHEN** a `.claude/settings.json` granting extra tools exists in SB4's workspace
- **THEN** the delegated session still uses only the configured allowlist

### Requirement: File scope and handoff
A delegated session SHALL operate within SB4's workspace. Input files SHALL reach it only through operator-approved transfers into `/workspace/inbox/`. Its deliverables SHALL be written under `/workspace/outbox/<run-id>/`, from where DSH retrieves them through the manager.

#### Scenario: Input from an approved transfer
- **WHEN** a file transferred into `/workspace/inbox/<transfer-id>/` is referenced in a delegated task
- **THEN** Claude can read it

#### Scenario: Deliverable retrieved by DSH
- **WHEN** a delegated run writes `summary.md` to its output directory
- **THEN** DSH can read `outbox/<run-id>/summary.md` from SB4 through the manager

### Requirement: Credential confinement
The Anthropic API key SHALL be supplied as a secret available only inside SB4. It SHALL NOT be present in DSH, the manager, SB1–SB3, any image, the repository or any manager result or audit record.

#### Scenario: Key absent outside SB4
- **WHEN** DSH, the manager, SB1–SB3, the repository, `compose.yaml`, env files and built images are searched for the Anthropic key value
- **THEN** it is not found

#### Scenario: Key not echoed in results
- **WHEN** any delegation result or audit record is inspected
- **THEN** it does not contain the key value

### Requirement: Bounded runtime
Each delegation SHALL be bounded by a turn limit and by the manager task timeout. When the timeout fires, the delegation and every process it started SHALL be terminated.

#### Scenario: Timeout terminates the run
- **WHEN** a delegation exceeds its manager timeout
- **THEN** the task status is `timed_out`, and no Claude or tool process from that run remains in SB4

#### Scenario: Turn limit reached
- **WHEN** a delegation reaches its turn limit before finishing
- **THEN** the result has status `error` with category `max_turns`

### Requirement: Failure categories
Failed delegations SHALL report exactly one category: `invalid_task`, `credential_missing`, `auth_failed`, `network`, `max_turns`, `sdk_error` or `aborted`. A short diagnostic SHALL be included, free of file contents and credentials.

#### Scenario: Missing key
- **WHEN** SB4 has no Anthropic key secret and a task is delegated
- **THEN** the result has status `error` with category `credential_missing`

#### Scenario: Invalid key
- **WHEN** the configured key is rejected by Anthropic
- **THEN** the result has status `error` with category `auth_failed`

### Requirement: DSH delegation tool
In a session bound to SB4, the agent SHALL have a `claude_delegate` tool. It takes task text and an optional turn limit and timeout, and presents Claude's final answer, the run ID and output directory, or the failure category, to the session. It SHALL NOT accept a sandbox or credential argument.

#### Scenario: Delegation from DSH
- **WHEN** an agent in an `SB4` session calls `claude_delegate` with a task
- **THEN** the session shows Claude's final answer or failure category, and the manager audit log records an SB4 task for that session
