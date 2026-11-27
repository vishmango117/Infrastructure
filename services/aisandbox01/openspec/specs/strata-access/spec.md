# strata-access Specification

## Purpose
Lets a sandbox use a Tailscale service without joining the tailnet itself: the host runs a single-target
TCP forwarder, the sandbox dials it, and DSH exposes the same endpoint as a model route.

## Requirements

### Requirement: Host-provided tailnet reachability
Containers SHALL reach tailnet services only through a host-side TCP forwarder; no container SHALL run a Tailscale node. The forwarder SHALL dial a single configured tailnet `host:port` and expose it on a host port that containers reach as `host.docker.internal:<port>`.

#### Scenario: Sandbox reaches strata through the host
- **WHEN** `scripts/tailnet-forward.sh` runs with `TAILNET_TARGET=<strata-tailnet-ip>:47832` and SB5 requests its `STRATA_BASE_URL`
- **THEN** the request is answered by the strata API

#### Scenario: No direct tailnet route from the sandbox
- **WHEN** SB5 requests `http://<strata-tailnet-ip>:47832` directly
- **THEN** the request fails and never reaches the tailnet

#### Scenario: Forwarder absent fails visibly
- **WHEN** the forwarder is not running and SB5 requests its `STRATA_BASE_URL`
- **THEN** the request fails with a connection error; nothing falls back to another route

### Requirement: Strata model route
DSH SHALL expose a `strata` provider whose base URL comes from `STRATA_BASE_URL`, whose API key comes from `STRATA_API_KEY` in the environment (`apiKeyEnv`), and whose model ids come from `STRATA_MODELS`.

#### Scenario: Model is selectable and usable
- **WHEN** an operator selects the strata model in a new session and sends a message
- **THEN** the reply is produced by the strata endpoint and the provider name never appears as a hardcoded secret in the overlay
