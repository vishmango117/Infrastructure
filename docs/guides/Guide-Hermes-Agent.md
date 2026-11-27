---
tags: [guide, hermes, agent]
---
# Hermes Agent

## What it is
Hermes Agent (Nous Research) is an always-on AI agent. It keeps sessions, skills, memories and credentials in one data directory. It has a web dashboard and can run commands.

## Where it runs
Guest `ai-sandbox-02`, group `ai_sandbox`. One Docker Compose service, container `hermes`, image `nousresearch/hermes-agent:<tag>`. Role: `hermes_agent`. Runbook: [[hermes-agent]].

## Files on the guest
| Path | Holds |
|---|---|
| `/srv/services/hermes/compose.yml` | Compose file written by Ansible |
| `/srv/services/hermes/data/` | All state, mode 0700. Mounted at `/opt/data` |
| `/srv/services/hermes/data/config.yaml` | Model, provider, reasoning effort |
| `/srv/services/hermes/data/.env` | Keys and dashboard login, mode 0600 |

`config.yaml` and `.env` are **seeded once**. The container adds `_config_version` and an API key to them. To apply a change, delete the file and run the role again.

## Use it
- Dashboard: `http://<ai-sandbox-02-ip>:9119/`. Username `operator`. Password in `private.yml`.
- Command line:
```sh
sudo docker exec hermes hermes chat -Q -q "say ok"
sudo docker exec hermes hermes config get model --json
sudo docker exec hermes hermes sessions list
sudo docker exec hermes hermes doctor
```
- Check the login gate: `curl -s http://<ip>:9119/api/status` shows `auth_required: true` and `basic`.

## Change settings
Edit `ansible/inventory/host_vars/ai_sandbox_02.yml` (model, base URL, tag, reasoning effort) or `private.yml` (keys). Then:
```sh
ssh <guest> 'sudo rm /srv/services/hermes/data/config.yaml'   # or .env, as needed
ansible-playbook playbooks/site.yml --limit ai_sandbox_02 -e live_apply=true
```

## Upgrade
1. Back up the data directory: `sudo tar -czf pre-upgrade.tgz -C /srv/services/hermes/data .`
2. Set `hermes_image_tag` to a versioned tag. List tags on Docker Hub, repository `nousresearch/hermes-agent`.
3. Run the playbook. Sessions, skills and config stay.
4. Roll back by setting the old tag.

## API server (off by default)
Set `hermes_api_server_enabled: true`, a key of at least 8 characters in `private.yml`, and a ufw rule for port 8642. Requests need `Authorization: Bearer <key>`. Turning it off needs a manual ufw rule delete.

## Gotchas found here
- The model needs at least 64,000 tokens of context.
- The LAN gateway rejects reasoning effort `medium`. The role sets `high`.
- Hermes can run commands inside its container and reach the LAN. Keep the dashboard off the internet.
- The dashboard is plain HTTP.
