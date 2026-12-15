# Spec Delta

## Purpose

Turns monitoring signals into notifications the owner receives, with urgency set by the criticality tier and without noise from guests that are off by design or from failures already explained by a down host.

## ADDED Requirements

### Requirement: Alerts fire only for things expected to be up
A service or machine alert SHALL fire only when the catalog's expected state is `up` and the probe has failed for longer than the tier's wait: 1 minute for tier 1, 5 minutes for tier 2, 15 minutes for tier 3. Entries expected `stopped` or `planned` MUST NOT fire a down alert.

#### Scenario: Expected-up service fails
- **WHEN** a tier 2 service expected `up` fails its probe for 5 minutes
- **THEN** a down alert fires labelled with the service, tier, VM and stack

#### Scenario: Stopped by design stays quiet
- **WHEN** a guest expected `stopped` is off
- **THEN** no alert fires

### Requirement: A guest that differs from its expected state is reported
An alert SHALL fire at tier 3 when an entry expected `stopped` answers for 15 minutes, so the catalog is corrected or the guest is stopped.

#### Scenario: Stopped guest started
- **WHEN** a guest expected `stopped` answers for 15 minutes
- **THEN** an expected-state mismatch alert fires at tier 3

### Requirement: The DNS service alerts as a pair
One resolver down SHALL fire a tier 2 alert. Both resolvers down SHALL fire a tier 1 alert for the DNS service.

#### Scenario: One resolver
- **WHEN** DNS-01 fails and DNS-02 answers
- **THEN** a tier 2 alert names DNS-01 and the DNS service is degraded

#### Scenario: Both resolvers
- **WHEN** both resolvers fail
- **THEN** a tier 1 DNS service alert fires

### Requirement: Capacity and backup alerts are raised before failure
Alerts SHALL fire for a Proxmox node with less than 1 GiB memory free or more than 2 GiB swap in use for 15 minutes (tier 2), a filesystem above 85 percent (tier 2) or 95 percent (tier 1), and a backed-up guest whose last successful backup is older than 26 hours (tier 2).

#### Scenario: Backup too old
- **WHEN** a guest's last successful backup is 27 hours old
- **THEN** a tier 2 backup alert fires naming the guest

#### Scenario: Node in swap
- **WHEN** a node has 11 GiB of swap in use for 15 minutes
- **THEN** a tier 2 memory pressure alert fires naming the node

### Requirement: Tier sets delivery
Tier 1 alerts SHALL be sent to the owner channel at once and repeated every hour until resolved. Tier 2 alerts SHALL be sent after a 5-minute grouping wait and repeated every 4 hours. Tier 3 alerts MUST NOT be pushed; they appear in the daily digest. Resolution of a pushed alert SHALL be sent.

#### Scenario: Tier 3 not pushed
- **WHEN** a tier 3 alert fires
- **THEN** nothing is sent to the owner channel and the alert is listed in the next digest

#### Scenario: Resolved
- **WHEN** a pushed alert resolves
- **THEN** a resolved message is sent to the owner channel

### Requirement: A down host suppresses what runs on it
While a machine is down, alerts for services the catalog places on it SHALL be suppressed. While a Proxmox node is down, alerts for guests on it SHALL be suppressed. The suppressing alert MUST still be delivered.

#### Scenario: Host down
- **WHEN** coreservices stops answering
- **THEN** one machine alert is sent and the Jellyfin, Calibre-Web and Immich down alerts are suppressed

### Requirement: The monitor's own failure is noticed from outside
An always-firing heartbeat SHALL be sent from the monitoring guest to a watcher that does not run on it. When the heartbeat stops for 10 minutes, the owner SHALL be notified through a path that does not depend on the monitoring guest.

#### Scenario: Monitoring guest down
- **WHEN** the monitoring guest is powered off for 10 minutes
- **THEN** the owner receives a monitoring-down notification

### Requirement: Silences are explicit and expire
The owner or the responder on the owner's request SHALL be able to silence an alert for a stated time. Every silence MUST have an end time and a comment.

#### Scenario: Maintenance silence
- **WHEN** a silence is created for planned work on DNS-02 for 2 hours
- **THEN** DNS-02 alerts are not sent during that time and resume after it

### Requirement: Channel credentials are never committed
The channel credential and heartbeat endpoint SHALL come from gitignored files named by file and variable.

#### Scenario: Scan finds no credential
- **WHEN** the repository is scanned with `gitleaks`
- **THEN** no channel token, webhook URL or heartbeat URL is found
