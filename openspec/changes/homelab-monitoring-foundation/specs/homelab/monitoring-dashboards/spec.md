# Spec Delta

## Purpose

Defines the Grafana dashboards that give the owner one overview of the Homelab with views split by virtual machine and by service, provisioned from the repository and behind a login.

## ADDED Requirements

### Requirement: An overview dashboard is the landing page
Grafana SHALL open on a Homelab Overview dashboard that shows node health, guest power state against expected state, service health by tier, and the top consumers of CPU and memory. Tier 1 items SHALL be at the top.

#### Scenario: Landing page
- **WHEN** the owner logs in to Grafana
- **THEN** the Homelab Overview dashboard is shown

#### Scenario: Off-by-design guests are not red
- **WHEN** a guest with expected state `stopped` is off
- **THEN** the overview shows it as off by design, not as failed

### Requirement: A by-VM dashboard shows each node and guest
A By Virtual Machine dashboard SHALL let the owner choose a node and a guest, and SHALL show the hypervisor view of the guest, the host metrics from inside it when available, the containers on it, and the services the catalog places on it.

#### Scenario: Guest with an agent
- **WHEN** the owner selects a Linux guest with node_exporter
- **THEN** CPU, memory, swap, filesystems, network and its containers are shown

#### Scenario: Guest without an agent
- **WHEN** the owner selects a Windows or appliance guest
- **THEN** the hypervisor metrics are shown and the in-guest panels say no agent is installed

### Requirement: A by-service dashboard shows each service
A By Service dashboard SHALL let the owner choose a service from the catalog and SHALL show its health history, response time, tier, expected state, host VM, and the CPU, memory and restarts of its Compose stack, broken down by container.

#### Scenario: Compose service
- **WHEN** the owner selects Immich
- **THEN** its probe history and the resource use of its Compose stack (as running) and each of its containers are shown

#### Scenario: Non-Compose service
- **WHEN** the owner selects a service with no Compose stack, such as PBS
- **THEN** its probe history and its host VM's metrics are shown

### Requirement: Views link to each other
Every service shown SHALL link to the By Virtual Machine view of its host VM, and every guest's service list SHALL link to the By Service view of each service.

#### Scenario: Drill from service to VM
- **WHEN** the owner follows the host VM link on a service
- **THEN** the By Virtual Machine dashboard opens with that guest selected

### Requirement: Dashboards and data sources are provisioned from the repository
Dashboards and data sources SHALL be deployed as files by Ansible. A change made only in the Grafana UI MUST NOT survive a redeploy.

#### Scenario: Redeploy restores the files
- **WHEN** a provisioned dashboard is edited in the UI and the playbook runs again
- **THEN** the dashboard matches the repository file

### Requirement: Grafana requires a login
Grafana SHALL require a login for every page. Anonymous access MUST be off. The admin password SHALL come from a gitignored file.

#### Scenario: Anonymous visitor
- **WHEN** a browser without a session opens Grafana
- **THEN** it is sent to the login page

### Requirement: The old coreservices monitoring project is retired
After the new dashboards are verified, the `monitoring` Compose project SHALL be removed from coreservices and from the repository, so one Grafana remains.

#### Scenario: One Grafana
- **WHEN** retirement is complete
- **THEN** no Grafana or standalone cAdvisor container from the old project runs on coreservices and the catalog points Grafana at the monitoring guest
