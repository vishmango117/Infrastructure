# Spec Delta

## Purpose

Defines the service catalog and the health checks built from it, so every user-facing service and every machine has a known expected state, a criticality tier and a probe that says whether it answers.

## ADDED Requirements

### Requirement: The service catalog lists every user-facing service
The catalog SHALL hold one entry per user-facing service with: name, check type, target host name, expected state, criticality tier, host VM and Compose stack (empty when the service is not a Compose project). Committed entries MUST hold names only, no addresses.

#### Scenario: Entry is complete
- **WHEN** the catalog is validated
- **THEN** every entry has all fields, and validation fails naming any entry that lacks one

#### Scenario: No address committed
- **WHEN** the catalog file is scanned for IPv4 addresses
- **THEN** none is found

### Requirement: Expected state is one of up, stopped or planned
Each catalog entry and each machine SHALL have an expected state. `up` is probed and its failure counts. `stopped` is probed and shown as off by design, and its failure does not count. `planned` is not probed.

#### Scenario: Stopped by design
- **WHEN** a guest with expected state `stopped` does not answer
- **THEN** it is shown as off by design, not as failed

#### Scenario: Stopped guest starts
- **WHEN** a guest with expected state `stopped` answers
- **THEN** it is shown as up and flagged as differing from its expected state

#### Scenario: Planned is not probed
- **WHEN** an entry has expected state `planned`
- **THEN** no probe is configured for it

### Requirement: Criticality tiers follow the owner's ranking
Each entry SHALL carry tier 1 (critical), 2 (important) or 3 (best effort). The initial ranking SHALL be: tier 1 for the DNS service, both Proxmox nodes, the NAS and the monitoring heartbeat; tier 2 for a single DNS resolver, PBS, the controller, the bastion, Meridian, DSH with Keycloak, Rakazo and each Traefik; tier 3 for Immich, Jellyfin, Calibre-Web, Grafana, the game servers and RustDesk.

#### Scenario: Tier recorded with every probe result
- **WHEN** a probe result is stored
- **THEN** it carries the entry's tier as a label

### Requirement: Machines are checked by ping, services by their own protocol
Every node, guest and network device in the catalog SHALL get an ICMP probe. Every service SHALL get a probe on its own protocol: HTTP(S) status for web services, TCP connect for others, and a DNS query for resolvers. A machine answering ping MUST NOT count as its services being up.

#### Scenario: Service down on a live host
- **WHEN** Immich stops answering while its host still answers ping
- **THEN** the Immich probe fails and the host probe succeeds

#### Scenario: Resolver answers a real query
- **WHEN** a DNS resolver is probed
- **THEN** the probe sends a query for a known internal name and succeeds only on a correct answer

### Requirement: Probes do not depend on internal DNS
Probe targets SHALL be rendered to addresses at deploy time from private inventory data, and the prober SHALL NOT resolve them through the internal resolvers. HTTPS probes SHALL still send the service's host name.

#### Scenario: DNS outage does not fail every service
- **WHEN** both internal resolvers are down
- **THEN** the DNS service probe fails and probes of other services still report their own state

### Requirement: The DNS resolvers are judged as a pair
The DNS service SHALL be reported degraded when one resolver fails and down only when both fail. Each resolver SHALL also be reported on its own at tier 2.

#### Scenario: One resolver down
- **WHEN** DNS-01 fails and DNS-02 answers
- **THEN** the DNS service shows degraded and DNS-01 shows down

#### Scenario: Both down
- **WHEN** both resolvers fail
- **THEN** the DNS service shows down at tier 1

### Requirement: Probe frequency follows the tier
Tier 1 entries SHALL be probed every 15 seconds and tier 2 and 3 entries every 60 seconds.

#### Scenario: Tier 1 interval
- **WHEN** the probe configuration is rendered
- **THEN** tier 1 targets have a 15-second interval and the rest 60 seconds
