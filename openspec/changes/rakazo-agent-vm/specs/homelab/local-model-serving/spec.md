# Spec Delta

## Purpose

Defines headless model serving on the agent guest: a model server that runs without a desktop application, serves only declared models, stays private to the host, and is reachable by consumers through declared endpoints.

## ADDED Requirements

### Requirement: Model serving runs headlessly as a managed service
The guest SHALL run LM Studio's headless daemon (`llmster`) under the admin user as a service that starts on boot and survives restarts, with no desktop application or interactive session required.

#### Scenario: Server is up after boot
- **WHEN** the guest boots and configuration has completed
- **THEN** the model server answers its models listing on its declared port without any operator action

#### Scenario: Service failure is visible
- **WHEN** the daemon or server fails to start
- **THEN** the service reports a failed state with the reason, and configuration verification fails rather than reporting success

### Requirement: Served models come from declared variables
The set of models the guest downloads and serves SHALL be defined by configuration variables; adding, removing or changing a model requires editing those variables and re-running configuration.

#### Scenario: Declared model is present
- **WHEN** configuration completes for a declared model
- **THEN** that model is downloaded on the guest and listed as available to the server

#### Scenario: Undeclared model is not served
- **WHEN** a consumer requests a model absent from the declared set
- **THEN** the request fails with an unknown-model error rather than silently downloading or substituting a model

### Requirement: The model server stays private to the guest
The model server SHALL bind to loopback only, and SHALL NOT be published on a public interface or reachable directly from other guests.

#### Scenario: LAN client cannot reach it
- **WHEN** another guest connects to the model server's port
- **THEN** the connection is refused

#### Scenario: Tunnelled client can reach it
- **WHEN** the operator exposes that endpoint through a declared tunnel and authorises the request
- **THEN** the models listing returns over the tunnel hostname

### Requirement: Inference resource use is bounded
The guest SHALL declare ceilings for memory and CPU used by inference, default to CPU-only operation, and fail configuration when the declared model cannot fit those ceilings.

#### Scenario: Ceiling holds under load
- **WHEN** a declared model runs inference at its configured ceiling
- **THEN** the process stays within the declared memory and CPU limits and the guest remains responsive enough for SSH administration

#### Scenario: GPU acceleration is opt-in
- **WHEN** no GPU setting is declared
- **THEN** serving uses CPU only, and enabling GPU requires an explicit variable plus a documented host-side change

### Requirement: Consumers reach models through declared endpoints
Rakazo bots SHALL reach the local server through its OpenAI-compatible endpoint, and Claude Agent SDK clients SHALL be configured with one declared base URL and credential source; both come from gitignored variables.

#### Scenario: Rakazo bot uses a local model
- **WHEN** a bot is configured with the local endpoint and a declared model name
- **THEN** its requests are served by the guest's own model server without leaving the guest for that call

#### Scenario: Agent SDK client uses the Anthropic path
- **WHEN** an agent SDK client is configured with the declared base URL and credential
- **THEN** it authenticates successfully against that endpoint, and no key appears in a committed file or world-readable path

#### Scenario: Local model through the Anthropic Messages API needs a bridge
- **WHEN** an agent SDK client is pointed at a local model rather than Anthropic's API
- **THEN** configuration states that an Anthropic-Messages-compatible bridge is required, and refuses to claim success without one

### Requirement: Model state survives reconfiguration
Re-running configuration SHALL NOT delete downloaded models or the daemon's stored settings.

#### Scenario: Reconfigure keeps models
- **WHEN** configuration runs twice in a row
- **THEN** previously downloaded models are still listed and the second run reports no destructive change
