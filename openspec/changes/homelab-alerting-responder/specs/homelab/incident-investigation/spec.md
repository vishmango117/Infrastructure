# Spec Delta

## Purpose

Defines how the Hermes responder follows up on alerts: it investigates with read-only access, explains the probable cause with evidence, records the incident in the vault and never changes the systems it investigates.

## ADDED Requirements

### Requirement: The responder picks up new alerts by tier
The responder SHALL read active alerts from Alertmanager on a schedule of at most every 5 minutes. It SHALL start an investigation for each new tier 1 alert at the next run and for each new tier 2 alert within one hour. Tier 3 alerts SHALL be handled in the daily digest.

#### Scenario: Tier 1 picked up
- **WHEN** a tier 1 alert becomes active
- **THEN** the responder's next scheduled run starts an investigation for it

#### Scenario: Tier 3 deferred
- **WHEN** a tier 3 alert becomes active
- **THEN** no immediate investigation starts and the alert appears in the next digest

### Requirement: One incident per alert group
Alerts with the same service or machine that fire together SHALL be handled as one incident. A later run SHALL update the incident rather than open a second one, and SHALL close it when every alert in it resolves.

#### Scenario: Repeated runs
- **WHEN** the same alert is still active on the next run
- **THEN** no second report is sent unless the evidence or state changed

#### Scenario: Resolution closes
- **WHEN** all alerts of an incident resolve
- **THEN** the incident is marked resolved with its duration

### Requirement: Investigation is read-only by permission
The responder SHALL investigate guests only through the `observer` account. That account SHALL be able to read container state, container logs, unit status and the journal, and MUST NOT be able to start, stop, restart, edit or remove anything.

#### Scenario: Read allowed
- **WHEN** the observer account reads a container's recent logs
- **THEN** the logs are returned

#### Scenario: Change refused
- **WHEN** the observer account tries to restart a container or a unit
- **THEN** the system refuses it

### Requirement: The report explains cause with evidence
Each incident report SHALL state: what is affected, tier, since when, what else is affected, the evidence read (metric values, container state, log lines), the probable cause with a confidence level, and the suggested next step. A report MUST NOT include addresses, VM IDs or secrets.

#### Scenario: Report content
- **WHEN** an investigation finishes
- **THEN** the report contains every listed field and no address, VM ID or secret

#### Scenario: Unknown cause
- **WHEN** the evidence does not point to a cause
- **THEN** the report says the cause is unknown and lists what was checked

### Requirement: The responder never acts
The responder MUST NOT change any guest, container, service, DNS record, firewall rule or repository file while investigating. A suggested fix SHALL be stated as a next step for the owner.

#### Scenario: Fix suggested, not applied
- **WHEN** the investigation finds a crashed container
- **THEN** the report suggests restarting it and nothing is restarted

### Requirement: Incidents are recorded in the vault
Every tier 1 and tier 2 incident SHALL be appended to the vault's `Deployed/Status-Log.md` with time, service, tier, summary, cause and outcome, free of addresses and VM IDs.

#### Scenario: Status-Log entry
- **WHEN** a tier 2 incident closes
- **THEN** the Status-Log has one entry for it with its duration and cause

### Requirement: A daily digest summarises the rest
Once a day the responder SHALL send a digest listing tier 3 alerts, expected-state mismatches, open silences with their end times, incidents of the last day and capacity trends near their thresholds.

#### Scenario: Quiet day
- **WHEN** nothing happened in the last day
- **THEN** the digest says so in one line

### Requirement: The responder reports when it cannot see
When the responder cannot reach Alertmanager or Prometheus on two runs in a row, it SHALL notify the owner that monitoring cannot be read and from where it tried.

#### Scenario: Monitor unreachable
- **WHEN** two consecutive runs fail to reach Alertmanager
- **THEN** the owner receives a message saying the responder cannot read the monitor
