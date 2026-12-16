# Design

## Context

See `proposal.md - Why`. What this change builds on:

- `homelab-monitoring-foundation` provides `monitoring-01`, the catalog labels (`service`, `vm`, `stack`, `tier`, `expect`), the per-service state rules and the DNS pair rule. Alert rules reuse those rules; they do not repeat the probe logic.
- The Hermes `infrastructure` profile runs on the owner's Mac. Its gateway has no messaging platform configured and it has no scheduled job (read 2026-12-15). Hermes can reach LAN guests only while the Mac is at home; remotely only the second Proxmox node is on the agent's tailnet.
- The planned Hermes server guest (`ai-sandbox-02`, change `hermes-agent-vm`) is not present in Proxmox today.
- The agent logs in to guests as `administrator`, which has full sudo. Using it for investigations would make "read-only" a promise, not a permission.
- `Deployed/Status-Log.md` in the vault is hand-written and safe from the export script.
- The primary node runs with 11 GiB swap in use today, so the node memory alert will fire on the day it is deployed.

## Goals / Non-Goals

**Goals:**
- The owner hears about tier 1 failures within minutes, from Alertmanager directly, whether or not Hermes is running.
- Hermes adds diagnosis, not a second copy of the alert.
- The responder's read-only rule is enforced by the account it uses.

**Non-Goals:**
- Automatic remediation of any kind.
- Log aggregation.

## Decisions

**1. Two paths: Alertmanager pushes, Hermes follows up.**
Alertmanager sends tier 1 and tier 2 straight to the owner channel. Hermes reads Alertmanager's API on a schedule and sends a separate investigation report. If Hermes is asleep, away or broken, the owner still gets the alert. Alternative: Alertmanager sends only to Hermes, Hermes forwards. Rejected: the agent becomes a single point for paging.

**2. Hermes polls; Alertmanager does not call Hermes.**
A Hermes cron job reads `/api/v2/alerts` every 5 minutes. Nothing needs to reach into the responder host, so no inbound port or webhook endpoint is opened on the Mac or a guest. Alternative: an Alertmanager webhook to Hermes. Rejected for now: it needs a reachable, authenticated endpoint on the responder; the tier 1 path does not depend on Hermes anyway.

**3. Tier routing and repetition.**
Routes by the `tier` label: tier 1 `group_wait 30s`, `repeat_interval 1h`; tier 2 `group_wait 5m`, `repeat_interval 4h`; tier 3 to a null receiver (Hermes lists it in the digest). Firing waits are in the rules (1, 5 and 15 minutes). `send_resolved` is on for pushed tiers.

**4. Inhibition by catalog placement.**
Alertmanager inhibit rules: a `MachineDown` alert inhibits `ServiceDown` alerts with the same `vm`; a `NodeDown` alert inhibits `MachineDown` alerts with the same `node`. The DNS pair is handled in the recording rule, not by inhibition.

**5. Heartbeat to an outside watcher.**
An always-firing `Heartbeat` alert routes to a dead man's switch that does not run on `monitoring-01`. The watcher choice is an owner decision (see decision 9). The responder's own check (the "reports when it cannot see" requirement in the `incident-investigation` spec: two failed runs) is a second, weaker watcher that only works while Hermes runs.

**6. The `observer` account, read-only by construction.**
Baseline adds an `observer` user (opt-in per group, default on) with its own SSH key, no password, no shell sudo, membership in `systemd-journal` for the journal, and a sudoers entry for one wrapper, `/usr/local/sbin/observer-docker`. The wrapper allows only `ps`, `logs --tail <n> <container>`, `stats --no-stream`, and `inspect` with a fixed format that returns state, health, image, restart count and start time, never the environment. `systemctl status` and `is-failed` need no root. Alternative: add `observer` to the `docker` group. Rejected: the `docker` group is root-equivalent. Alternative: reuse `administrator`. Rejected: see Context.

**7. The responder is a Hermes skill plus one cron job.**
The skill holds the investigation procedure: read the alert, query Prometheus for the service, VM and node, SSH as `observer` for container state, logs and units, decide a probable cause, write the report, append the Status-Log. The cron job runs every 5 minutes for alerts and once a day for the digest. Incident state (id, alerts, last report hash) is kept in the Hermes profile's state directory so repeated runs update rather than duplicate. Skill and cron live in the Hermes profile, not the repository; `docs/hermes-agent.md` documents them.

**8. Prometheus and Alertmanager APIs open only to known readers.**
Ports for Prometheus and Alertmanager are allowed from the controller and the responder host only (gitignored variable `monitoring_api_readers`). Grafana stays the human entry point.

**9. Owner decisions required before apply.**
These three answers change configuration but not the specs. Task group 1 records them; nothing else starts before.

| Question | Options | Recommendation |
|---|---|---|
| Owner channel | Telegram bot; Discord webhook; email (SMTP); ntfy (self-hosted or ntfy.sh) | Telegram or Discord: native Alertmanager receivers, phone push, and Hermes can use the same platform for its reports |
| Where the responder runs | The Mac (works only at home and awake); the Hermes server guest from `hermes-agent-vm` (always on, not deployed today); `monitoring-01` (too little memory) | Start on the Mac; move to the Hermes server when it exists |
| Heartbeat watcher | A hosted dead man's switch (healthchecks.io or similar, free tier); a second Prometheus elsewhere; Hermes only | Hosted dead man's switch: it is the only option that works when both the monitor and the Mac are down |

**Owner answers (2026-12-16):** channel **Telegram bot**; the responder runs **on the Mac for now** (it moves to the Hermes server when that exists); the monitor watcher is **a hosted dead man's switch (healthchecks.io style)**. The owner creates the bot token, chat id and check URL and puts them in the gitignored `group_vars/monitoring/private.yml`, never in chat.

### Decision record (from the exploration with the owner)

| # | Question | Options | Owner answer | Result |
|---|---|---|---|---|
| 1 | How should alerts reach the owner? | Dashboards only; channel; Hermes reads on a schedule; both | Both | Decisions 1 and 2 |
| 2 | May the agent act on its own? | Restart automatically for low-risk classes; always ask | Ask with a plan if required, never automatic; depends on criticality | Responder read-only (decision 6); plans in `homelab-remediation-plans` |
| 3 | Criticality tiers | Draft ranking | Confirmed with Immich at tier 3, Meridian and PBS at tier 2 | Tier routing (decision 3) |

## Risks / Trade-offs

- **[Responder on the Mac misses incidents]** → Away from home or asleep, no investigation runs. Alerts still reach the owner (decision 1); the next run at home catches up on open alerts.
- **[Alert fatigue on day one]** → The primary node's swap alert fires immediately. Task 2.4 deploys rules in a silenced state for one day and reviews what fires before turning delivery on.
- **[Observer sees secrets in logs]** → Container logs can contain tokens. The skill quotes only the lines it needs and the report spec forbids secrets; the wrapper never returns the environment.
- **[Observer key compromise]** → It reads logs on every guest. The key is per responder host, kept out of the vault, and the account cannot change state.
- **[External heartbeat watcher]** → A hosted service learns that the Homelab exists and when it is down. Only a ping URL is sent; no data.
- **[Bastion trusts only its own key]** → The observer key must be added to `host_vars/bastion_01.yml` explicitly, or the bastion stays out of investigations.

## Migration Plan

1. Owner answers decision 9.
2. Deploy Alertmanager with rules and a silence on everything; review a day of would-be alerts; tune thresholds.
3. Wire the channel, send a test alert, lift the silence.
4. Set up the heartbeat; test by stopping Prometheus.
5. Roll out the observer account by role group; verify refusals.
6. Install the Hermes skill and cron job; run a game day.
7. Rollback: remove the Alertmanager service and the Hermes cron job; set the observer opt-in false. The foundation is unaffected.
