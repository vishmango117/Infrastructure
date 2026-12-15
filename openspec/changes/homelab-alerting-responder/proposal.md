# Proposal

## Why

`homelab-monitoring-foundation` gives the owner dashboards, but a dashboard only helps when someone looks at it. The owner wants both: alerts that reach them directly when something expected to be up goes down, and Hermes following up with an investigation that explains what happened. The owner also set the rule that the agent never acts on its own; this change keeps the responder strictly read-only, and remediation is the separate change `homelab-remediation-plans`.

## What Changes

- Add Alertmanager to the `observability` project on `monitoring-01` and alert rules built on the foundation's recording rules: service down, machine down, DNS degraded and down, node memory and swap pressure, filesystems filling, PBS backups too old, and a guest whose state differs from its expected state.
- Route by tier: tier 1 notifies at once and repeats until resolved, tier 2 notifies after a short grouping wait, tier 3 never pushes and goes into a daily digest. A machine or node that is down suppresses the alerts of what runs on it.
- Add an always-firing heartbeat alert watched from outside `monitoring-01`, so a dead monitor is noticed.
- Send notifications to one owner channel (choice pending, see design).
- Add a read-only `observer` account to Baseline that can read container state, logs and unit status but cannot change them.
- Add a Hermes responder: a scheduled job and skill in the Hermes `infrastructure` profile that reads Alertmanager and Prometheus, investigates new tier 1 and tier 2 alerts with the `observer` account, reports cause and evidence to the owner, writes the vault Status-Log, and compiles the daily tier 3 digest.

No **BREAKING** changes.

## Capabilities

### New Capabilities
- `homelab/alerting`: alert rules, tier-based routing and repetition, suppression by dependency, the heartbeat, silences and the owner notification channel.
- `homelab/incident-investigation`: the Hermes responder's read-only investigation, its report, its record in the vault, the daily digest and the read-only access it uses.

### Modified Capabilities
None. The foundation's capabilities are not archived yet; this change only reads their recording rules and catalog.

## Impact

- Depends on `homelab-monitoring-foundation` (recording rules, catalog, `monitoring-01`).
- New files: `observability` project additions (Alertmanager service, `alertmanager.yml.j2`, `rules/alerts.yml`, rule tests), `docs/alerting.md`, `docs/guides/Guide-Alerting-and-Responder.md`.
- Changed files: `ansible/roles/baseline/` (observer account and its sudoers allow-list), `ansible/inventory/group_vars/monitoring/main.yml` and its private example (channel secret, heartbeat URL), `docs/hermes-agent.md`, `docs/security.md`.
- Outside the repository: a skill and a cron job in the Hermes `infrastructure` profile, and possibly a messaging platform in that profile. The Hermes profile has no messaging platform and no scheduled job today.
- New secrets, gitignored: the channel credential (bot token, webhook URL or SMTP login), the heartbeat endpoint, and the observer account's SSH key.

## Out of scope

1. Any action that changes a guest, container or service, including restarts (change `homelab-remediation-plans`).
2. Logs collection; the responder reads logs on demand over SSH.
3. More than one notification channel.
4. On-call schedules or escalation to other people.
