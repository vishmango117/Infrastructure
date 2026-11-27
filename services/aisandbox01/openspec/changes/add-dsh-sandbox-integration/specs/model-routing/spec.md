# Spec Delta

## Purpose

Defines how the DSH orchestrator reaches its model providers (local LM Studio and the remote DeepSeek API) and confines provider credentials to the orchestrator.

## ADDED Requirements

### Requirement: Local inference through LM Studio
DSH SHALL offer LM Studio models through an OpenAI-compatible route at `http://<inference-host>:1234/v1`. The inference host SHALL come from the host environment file. LM Studio SHALL run outside all containers.

#### Scenario: LM Studio model answers
- **WHEN** LM Studio is running with a model loaded and the operator selects that model in a DSH session
- **THEN** the session receives a model response

#### Scenario: LM Studio unavailable
- **WHEN** LM Studio is not running and the operator sends a message with an LM Studio model selected
- **THEN** DSH reports a provider connection error and does not silently switch to another provider

### Requirement: Remote reasoning through DeepSeek API
DSH SHALL offer DeepSeek API models. The API key SHALL be held only in DSH's credential store on the persistent DSH home, and SHALL be entered by the operator through DSH's credential settings.

#### Scenario: DeepSeek model answers
- **WHEN** the operator has stored a DeepSeek API key and selects a DeepSeek model
- **THEN** the session receives a model response

#### Scenario: Key survives restart
- **WHEN** the DSH container is recreated
- **THEN** the stored DeepSeek credential is still available without re-entry

### Requirement: Explicit provider selection
The model provider used by a session SHALL be the one the operator selects. DSH SHALL NOT fall back to a different provider automatically.

#### Scenario: Selected provider is used
- **WHEN** the operator selects an LM Studio model for a session
- **THEN** requests for that session go only to LM Studio

### Requirement: Provider credentials confined to the orchestrator
The DeepSeek API key SHALL NOT be present in any image, Compose file, repository file, sandbox environment, or sandbox-readable path.

#### Scenario: Sandboxes cannot obtain the key
- **WHEN** each sandbox's environment, filesystem and reachable network services are searched for the DeepSeek key value
- **THEN** the key is not found

#### Scenario: Repository and images are clean
- **WHEN** the repository, `compose.yaml` and built images are searched for the key value
- **THEN** the key is not found

### Requirement: Credential file protected
The DSH credential store file SHALL be readable only by the DSH service user.

#### Scenario: File permissions
- **WHEN** the credential store file is inspected in the DSH container
- **THEN** it is owned by the DSH user and is not group- or world-readable
