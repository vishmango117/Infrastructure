# sandbox-egress Specification

## Purpose

Defines how sandboxes are isolated from each other on the network and which outbound destinations each sandbox may reach through the controlled egress path.

## Requirements

### Requirement: Per-sandbox network isolation
Each sandbox SHALL be attached only to its own internal network, which has no direct route to the internet, the host or other sandboxes. The only peers on a sandbox network SHALL be the egress proxy and, from change 2, the sandbox manager.

#### Scenario: Sandboxes cannot reach each other
- **WHEN** a process in SB2 attempts a TCP connection to any address or name of SB1, SB3 or SB4
- **THEN** the connection fails

#### Scenario: No direct internet route
- **WHEN** a sandbox process attempts a direct TCP connection to a public address without using the proxy
- **THEN** the connection fails

#### Scenario: No route to the host
- **WHEN** a sandbox process attempts a TCP connection to a service on the container host, including through its own network's gateway address
- **THEN** the connection fails, except name resolution, which the container runtime serves on the gateway address

### Requirement: Outbound HTTP(S) only through the egress proxy
Sandbox outbound access SHALL be possible only as HTTP or HTTPS (CONNECT) requests through the egress proxy, except for SB5's documented direct leg to the host tailnet forwarder. Each sandbox SHALL receive the proxy address through its standard proxy environment variables.

#### Scenario: Proxy is preconfigured
- **WHEN** a sandbox's environment is inspected
- **THEN** `HTTP_PROXY` and `HTTPS_PROXY` (and lowercase variants) point at the egress proxy

#### Scenario: SB5 bypasses the proxy only for the forwarder
- **WHEN** SB5's environment is inspected
- **THEN** `NO_PROXY` includes the host forwarder name and the proxy variables remain set for every other destination

### Requirement: Per-sandbox egress policy
The egress proxy SHALL identify the requesting sandbox by its network and apply that sandbox's policy:
- SB1: the inference endpoint only.
- SB2: any public destination.
- SB3: the configured package-registry allowlist.
- SB4: the configured Anthropic API allowlist.
- SB5: any public destination.
Anything not allowed SHALL be refused.

#### Scenario: SB1 is limited to inference
- **WHEN** SB1 requests the inference endpoint `<inference-host>:1234` through the proxy
- **THEN** the proxy does not refuse it on policy grounds

#### Scenario: SB1 internet request is refused
- **WHEN** SB1 requests `https://example.com` through the proxy
- **THEN** the proxy refuses the request with a policy denial

#### Scenario: SB2 reaches the public internet
- **WHEN** SB2 requests `https://example.com` through the proxy
- **THEN** the request succeeds

#### Scenario: SB3 reaches allowlisted registries only
- **WHEN** SB3 requests `https://pypi.org/simple/` and then `https://example.com` through the proxy
- **THEN** the first request succeeds and the second is refused with a policy denial

#### Scenario: SB4 reaches the Anthropic API only
- **WHEN** SB4 requests `https://api.anthropic.com` and then `https://example.com` through the proxy
- **THEN** the first request is not refused on policy grounds and the second is refused with a policy denial

### Requirement: Private destinations denied
The egress proxy SHALL refuse requests from any sandbox to loopback, link-local (including cloud metadata `169.254.169.254`), RFC 1918, CGNAT/VPN (`100.64.0.0/10`) and container-network addresses. The only exception SHALL be SB1's access to the inference endpoint.

#### Scenario: Metadata, LAN and VPN ranges are blocked
- **WHEN** SB2 requests `http://169.254.169.254/`, any RFC 1918 address, or any `100.64.0.0/10` address through the proxy
- **THEN** the proxy refuses the request with a policy denial

#### Scenario: Proxy cannot be used to reach another sandbox
- **WHEN** SB2 requests another sandbox's network address through the proxy
- **THEN** the proxy refuses the request with a policy denial

#### Scenario: SB5 cannot reach the tailnet through the proxy
- **WHEN** SB5 requests the tailnet address `<strata-tailnet-ip>:47832` through the proxy
- **THEN** the proxy refuses the request with a policy denial

### Requirement: Egress decisions are logged
The egress proxy SHALL log every request with source sandbox, destination, decision and timestamp.

#### Scenario: Denied request is recorded
- **WHEN** SB1 is refused access to `https://example.com`
- **THEN** the proxy log contains an entry attributing the denied request to SB1 with the destination and a denial decision

### Requirement: Allowlists are configuration
The SB3 and SB4 allowlists and the inference endpoint SHALL be defined in configuration files and environment values. Changing them SHALL NOT require editing image contents.

#### Scenario: Allowlist change takes effect on proxy restart
- **WHEN** the operator adds a domain to the SB3 allowlist file and restarts the proxy
- **THEN** SB3 can reach that domain and other sandboxes' policies are unchanged
