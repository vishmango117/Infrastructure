# Spec Delta

## Purpose

Collects host, container, hypervisor and backup metrics from every Proxmox node and Linux guest into one store, labelled so dashboards can split them by virtual machine and by Compose stack.

## ADDED Requirements

### Requirement: Every running Linux guest exposes host metrics
Every Linux guest managed by Baseline SHALL run node_exporter unless its host variables opt out. The metrics SHALL cover CPU, memory, swap, filesystems, disk I/O, network and systemd unit state.

#### Scenario: New guest gets the exporter
- **WHEN** Baseline runs on a guest that has not opted out
- **THEN** node_exporter runs, starts at boot and answers on its port

#### Scenario: Opt-out is honoured
- **WHEN** a guest sets the node_exporter opt-out variable to false
- **THEN** Baseline neither installs nor opens the exporter on that guest

### Requirement: Every Docker host exposes per-container metrics
Every guest managed by the `docker` role SHALL run cAdvisor unless its variables opt out. Container metrics SHALL carry the Compose project label so a container maps to its stack.

#### Scenario: Container maps to its stack
- **WHEN** Prometheus scrapes cAdvisor on a Docker host
- **THEN** each container series carries the Compose project name of that container

### Requirement: Exporters answer only the monitoring guest
The node_exporter and cAdvisor ports SHALL be allowed in each guest's firewall from the monitoring guest's address only. Other sources MUST be refused.

#### Scenario: Other source refused
- **WHEN** a host other than the monitoring guest connects to an exporter port
- **THEN** the connection is refused or dropped

#### Scenario: Monitoring guest allowed
- **WHEN** the monitoring guest scrapes the exporter
- **THEN** the scrape succeeds

### Requirement: Every guest is visible from the hypervisor side
Prometheus SHALL collect per-guest CPU, memory, disk, network and power state for every guest on both Proxmox nodes, including Windows, appliance and stopped guests, and per-node CPU, memory, swap and storage usage. Collection SHALL use a dedicated read-only Proxmox API token.

#### Scenario: Agentless guest is visible
- **WHEN** a guest has no node_exporter (Windows, TrueNAS, OPNsense)
- **THEN** its CPU, memory and power state still appear, labelled with its name and node

#### Scenario: Token cannot change anything
- **WHEN** the exporter's token is used for a write call
- **THEN** Proxmox refuses it with a permission error

### Requirement: Backup state is collected from PBS
Prometheus SHALL collect datastore usage and the time of the last successful backup per guest from the backup server, through a read-only PBS token.

#### Scenario: Last backup age is known
- **WHEN** the dashboards read the backup metrics
- **THEN** each backed-up guest shows the age of its last successful backup

### Requirement: Series carry VM and role labels
Every scraped target SHALL carry the labels `vm` (the guest or node name), `node` (the Proxmox node, where known) and `role` (the Stack or Role name). Addresses MUST NOT be used as the only identifying label.

#### Scenario: Query by VM name
- **WHEN** a dashboard filters on `vm="DNS-01"`
- **THEN** host, container and hypervisor series for that guest are returned

### Requirement: Retention and resolution are fixed
Prometheus SHALL keep 30 days of data and scrape exporters every 30 seconds.

#### Scenario: Old data expires
- **WHEN** data is older than 30 days
- **THEN** it is no longer stored
