---
tags: [guide, hermes, agent]
---
# Hermes Agent

## What it is
Hermes Agent (Nous Research) is an always-on AI agent. It keeps sessions, skills, memories and credentials in one Hermes home directory. In the Homelab it runs natively on the shared AI-sandbox guest and the operator's Hermes Desktop connects to it over SSH.

## Where it runs
Guest `ai-sandbox-01` (group `ai_sandbox`, the DSH host), as the unprivileged local account `hermes`. Role: `hermes_agent` (tag `hermes`). Runbook: [[hermes-agent]].

## Files on the guest
| Path | Holds |
|---|---|
| `/home/hermes/.hermes/` | All Hermes state: sessions, skills, memories, config. Mode 0700 |
| `/home/hermes/.hermes/config.yaml` | Model, provider, base URL (set with `hermes config set`) |
| `/home/hermes/.hermes/.env` | Provider key, mode 0600, seeded once |
| `/home/hermes/.local/bin/hermes` | The Hermes launcher |
| `/etc/systemd/system/hermes-gateway.service` | The gateway service (system scope, runs as `hermes`) |
| `/etc/systemd/system/user-<uid>.slice.d/50-hermes-limit.conf` | `MemoryMax` / `CPUWeight` ceiling for the account |
| `/etc/ssh/sshd_config.d/99-hermes.conf` | Key-only SSH for `hermes` |

The account has no sudo and no container or admin groups, so it cannot change DSH, its containers or the firewall.

## Use it
From the Mac, run commands as the Hermes account:

```sh
ssh aisandbox01-hermes
hermes chat -q "say ok"
hermes config get model --json
hermes sessions list
hermes doctor
```

## Connect from Hermes Desktop
Settings → Machines → Add connection → **SSH**: `hermes@aisandbox01-hermes:22`, name `aisandbox01`, Hermes path blank. The `Host aisandbox01-hermes` block lives in `~/.ssh/config` on the Mac (LAN first, `tailscale nc` second, `ControlMaster` on). Desktop attaches to the host gateway; no browser or webapp is involved.

If Desktop's SSH client ignores `~/.ssh/config`, use `hermes@aisandbox01:22` (the tailnet MagicDNS name).

## Change settings
Edit `ansible/inventory/host_vars/ai_sandbox_01.yml` on the controller, then:

```sh
ansible-playbook playbooks/site.yml --limit ai_sandbox_01 --tags hermes -e live_apply=true
```

To change the provider key, delete `/home/hermes/.hermes/.env` first (it is seed-once), then re-run the play.

## Upgrade
```sh
ansible-playbook playbooks/site.yml --limit ai_sandbox_01 --tags hermes -e live_apply=true -e hermes_agent_upgrade=true
```
This archives `/home/hermes/.hermes` to `/var/backups/hermes/` and then runs `hermes update --yes` as `hermes`.

## Capacity
Hermes shares the guest with DSH. The account is capped at `hermes_agent_memory_max` (default 3 GiB). Grow the guest through the `ai-sandbox-01` Stack variables only, after checking memory and disk thresholds (see `docs/operations-runbook.md`).

## Gotchas found here
- The guest's ufw rule for port 22 is `LIMIT`: a burst of new SSH connections gets refused. Batch guest commands into one SSH session and keep `ControlMaster` on the Mac.
- The model needs at least 64,000 tokens of context (model requirement).
- Hermes can run commands as its own account and reach the LAN through the host's network; it cannot touch DSH.
- No dashboard or webapp is served; only Desktop's SSH connection reaches the gateway.
