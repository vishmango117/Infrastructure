# Spec Delta

## Purpose

Defines Cloudflare Tunnel access as the only inbound path for guests that must not open ports: one named tunnel per published endpoint, hostnames and credentials supplied by the operator, and protection required before anything is reachable from the internet.

## ADDED Requirements

### Requirement: Each published endpoint has its own named tunnel
A guest SHALL run `cloudflared` as a service with one named tunnel per declared public endpoint, each with its own hostname from configuration; an endpoint that is not declared gets no tunnel.

#### Scenario: Declared endpoints are reachable
- **WHEN** the Role declares two public endpoints and configuration completes
- **THEN** two tunnels run as services, answering on their two distinct hostnames

#### Scenario: Undeclared endpoint stays unreachable
- **WHEN** an endpoint is running locally but not declared for tunnelling
- **THEN** no tunnel exists for it and it cannot be reached from outside the guest

### Requirement: Public access requires authorisation
Every tunnelled endpoint SHALL sit behind Cloudflare Access protection; an unauthenticated request to a published hostname MUST NOT reach the application.

#### Scenario: Unauthenticated request is denied
- **WHEN** a browser or client requests the tunnel hostname without an Access credential
- **THEN** the response is the Access challenge or refusal, and no application content or model listing is returned

#### Scenario: Authorised request succeeds
- **WHEN** the operator presents the configured Access credential
- **THEN** the request reaches the intended service over that hostname

### Requirement: Ephemeral tunnels are not an access path
Ephemeral (quick) tunnel URLs SHALL NOT be used as a deployment origin, recorded in configuration, or relied on for verification.

#### Scenario: Origin is always a declared hostname
- **WHEN** configuration writes the public origin for any service
- **THEN** it uses a declared hostname and never a generated ephemeral URL

### Requirement: Tunnel prerequisites are operator-supplied
The tunnel credential, the DNS zone and the Access policy SHALL be created by the operator outside this repository; configuration MUST fail with an actionable message when one is missing rather than inventing or silently reusing values.

#### Scenario: Missing credential fails clearly
- **WHEN** no tunnel credential exists on the guest
- **THEN** configuration stops, names the manual step to create it, and starts no half-configured tunnel service

#### Scenario: No DNS records are invented
- **WHEN** a declared hostname has no matching record in the operator's zone
- **THEN** verification reports the missing DNS step instead of creating records or choosing another hostname

### Requirement: A tunneled guest exposes no inbound port
A Role using tunnel access SHALL NOT open firewall holes, publish service ports beyond loopback, or register itself with any LAN reverse proxy or resolver.

#### Scenario: Listener audit is clean
- **WHEN** the guest's listening sockets and host firewall rules are audited after configuration
- **THEN** every published service listens on loopback only and no rule permits inbound access to it from another network

### Requirement: Tunnels survive restarts and are verified in both directions
Tunnel services SHALL start on boot, and verification SHALL confirm the tunnel answers over its hostname while a direct connection to the origin port remains unreachable off-guest.

#### Scenario: Reboot restores access
- **WHEN** the guest is rebooted
- **THEN** each declared tunnel answers again on its own hostname without operator action

#### Scenario: Direct path stays closed
- **WHEN** another guest connects to the origin service's address and port
- **THEN** the connection fails, proving the tunnel is the only inbound path
