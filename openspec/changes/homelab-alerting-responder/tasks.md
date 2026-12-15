# Tasks

## 1. Owner decisions

- [ ] 1.1 Record the owner's answers to design decision 9 (channel, responder location, heartbeat watcher) in the decision table of `design.md` and in the vault Decision note. Verify all three rows have an owner answer before any task in group 2 starts.

## 2. Alertmanager and rules

- [ ] 2.1 Add Alertmanager (image pinned by tag) to `observability.yml.j2` and `alertmanager.yml.j2` with tier routes, repeat intervals, `send_resolved`, the null receiver for tier 3 and the inhibit rules of design decision 4. Verify `amtool check-config` passes on the rendered file.
- [ ] 2.2 Add `rules/alerts.yml` on top of the foundation's recording rules: service down, machine down, node down, DNS resolver down, DNS service down, expected-state mismatch, node memory and swap, filesystem 85 and 95 percent, backup age over 26 hours, and `Heartbeat`. Verify `promtool check rules` passes.
- [ ] 2.3 Add `rules/alerts_test.yml` covering every scenario in the `alerting` spec (expected-up down, stopped quiet, mismatch, one and both resolvers, backup age, node swap, host-down inhibition through `amtool` routing tests). Verify `promtool test rules` and `amtool config routes test` pass for each case.
- [ ] 2.4 Deploy with a one-day silence covering all alerts. Verify Alertmanager shows the alerts that would fire, review them with the owner (the primary node swap alert is expected), adjust thresholds in the rules and tests, then remove the silence. Document thresholds in `docs/alerting.md`.

## 3. Owner channel

- [ ] 3.1 Add the chosen receiver to `alertmanager.yml.j2` with its credential from `group_vars/monitoring/private.yml` and a placeholder in `private.example.yml`. Verify `gitleaks` finds nothing and `git check-ignore` lists the real file.
- [ ] 3.2 Send a test alert at tier 1 and tier 2 with `amtool alert add`, then resolve it. Verify the owner receives both firing messages, the tier 2 one after the grouping wait, and both resolved messages; and that a tier 3 test alert sends nothing.

## 4. Heartbeat

- [ ] 4.1 Create the watcher check (owner action if it needs an account), route `Heartbeat` to it every minute, and set its grace period to 10 minutes. Verify the watcher shows the check as up.
- [ ] 4.2 Stop the Alertmanager container on `monitoring-01` for 11 minutes, then start it. Verify the owner receives the monitoring-down notification through the watcher, then the recovery. Document the test in `docs/alerting.md`.

## 5. Observer account

- [ ] 5.1 Add the `observer` user, its authorized key variable, `systemd-journal` membership, the `observer-docker` wrapper and its sudoers entry to `ansible/roles/baseline` behind `baseline_observer_enabled` (default true). Validate the sudoers file with `visudo -cf`. Document it in `docs/ansible.md` and `docs/security.md`. Verify `ansible-lint` passes and check mode on two guests shows only the observer additions.
- [ ] 5.2 Roll out by role group (Live VMs with `-e live_apply=true`), adding the observer key to `host_vars/bastion_01.yml`. Verify on three guests that `observer-docker ps`, `logs --tail 20`, `inspect` and `systemctl status` work, and that `docker restart`, `sudo systemctl restart`, `observer-docker inspect` without the fixed format, writing under `/etc` and `docker` without the wrapper are all refused.

## 6. Hermes responder

- [ ] 6.1 Write the Hermes skill `homelab-incident-responder` in the `infrastructure` profile: read alerts, group into incidents, query Prometheus, SSH as `observer`, write the report fields of the `incident-investigation` spec, append `Deployed/Status-Log.md`, keep incident state in the profile's `state/` directory. Verify a dry run against a recorded alert payload produces a report with every field and no address or VM ID.
- [ ] 6.2 Set up the chosen messaging platform in the Hermes profile if it is not the Alertmanager-only channel, and create two cron jobs: alerts every 5 minutes, digest once a day. Verify `hermes cron list` in the profile shows both, and a manual run of each delivers to the owner.
- [ ] 6.3 Game day with the owner's approval for each step: stop a tier 3 container (Calibre-Web), stop a tier 2 service (one DNS resolver), and power off `monitoring-01` briefly. Verify Calibre-Web appears only in the digest, the resolver produces one tier 2 alert and one investigation report naming the stopped container as cause, the Status-Log has the entry, the monitor outage reaches the owner through the heartbeat, and nothing was changed by the responder (compare `docker ps` before and after).
- [ ] 6.4 Run the responder with Alertmanager unreachable for two runs. Verify the owner receives the cannot-read-monitor message.

## 7. Documentation

- [ ] 7.1 Update `docs/alerting.md` (rules, tiers, routing, silences, heartbeat), `docs/guides/Guide-Alerting-and-Responder.md` (owner view: what each message means, how to silence), `docs/hermes-agent.md` (responder skill, cron jobs, observer key location), `docs/security.md` (observer account, API readers, channel secret by file and variable), `docs/operations-runbook.md` (responding to an alert) and `docs/monitoring.md` (link). In the vault update `Decisions/Decision-Homelab-Monitoring.md` (this change's status and the three owner decisions), `Architecture/` (alert path in the monitoring note), and `Infrastructure/Work-Tracking.md`. Verify no doc or note names a real address, VM ID or secret.

## Workflow follow-up

- Start `homelab-remediation-plans` after the game day in 6.3 passes and the owner has seen at least a week of reports.
- Archive this change after the owner confirms the verification results, updating the Decision note first.
