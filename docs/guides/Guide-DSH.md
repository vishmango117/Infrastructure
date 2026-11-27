---
tags: [guide, dsh, sandboxes]
---
# DSH multi-sandbox stack

## What it is
DSH is an agent shell. This stack runs it next to five locked-down sandboxes. An agent works inside a sandbox through a manager and a per-sandbox runner. The source tree is `services/aisandbox01/`.

## Where it runs
Guest `ai-sandbox-01`, group `ai_sandbox`, on rootful Podman. See [[Guide-Podman]]. Role: `dsh_stack`. Runbook: [[dsh-stack]].

## Parts
| Part | Purpose |
|---|---|
| `dsh` | The agent shell and web UI. Not published |
| `sandbox-manager` | The only path from an agent to a sandbox. Not published |
| SB1 General | Routine private work |
| SB2 Research | Web research, downloaded files |
| SB3 Development | Builds, packages, tests |
| SB4 (claude) | A sandbox for Claude-related work. See the stack README |
| SB5 Strata | Reaches the model gateway through a forwarder |
| `egress-proxy` | Squid. Sandboxes reach the internet only through it |
| Keycloak, oauth2-proxy, token-gate | Login. See [[Guide-SSO-and-Egress]] |

## Get in
1. Open `http://<ai-sandbox-01-ip>:8443/` from the LAN.
2. Sign in as `operator` with the password in `/opt/dsh/credentials/sso-operator-password`.
3. The first visit exchanges a launch token on the server side.

Addresses and passwords: Obsidian note `Current-Deployment`.

## Use the manager API (from the guest)
The manager listens on port 8600 inside an internal network. Every `/v1` call needs `Authorization: Bearer <client-token>`.
```sh
curl -s -H "Authorization: Bearer $(sudo cat /opt/dsh/credentials/client-token)" http://<manager-ip>:8600/v1/sandboxes
curl -s -X POST -H "Authorization: Bearer <token>" -H "Content-Type: application/json" \
  -d '{"argv":["bash","-lc","ls /workspace"]}' http://<manager-ip>:8600/v1/sandboxes/SB3/tasks
curl -s -H "Authorization: Bearer <token>" http://<manager-ip>:8600/v1/tasks/<task_id>
```
Find the manager address: `sudo podman inspect dsh-sandbox-manager-1 --format '{{range $k,$v := .NetworkSettings.Networks}}{{$k}}={{$v.IPAddress}} {{end}}'` and use the `net-control` address.

## Operator actions (host shell only)
```sh
$COMPOSE --env-file env/ubuntu-podman.env exec sandbox-manager python -m manager.cli transfers list
$COMPOSE --env-file env/ubuntu-podman.env exec sandbox-manager python -m manager.cli transfers approve <id>
$COMPOSE --env-file env/ubuntu-podman.env exec sandbox-manager python -m manager.cli restart SB1
```

## Deploy or update
```sh
python3 ansible/inventory/generate.py
ansible-playbook playbooks/site.yml --limit ai_sandbox_01 -e live_apply=true --diff
```
Secrets generate once on the guest. Reruns keep them.

## Gotchas
- Plain HTTP and Keycloak dev mode: LAN only.
- The `client-token` runs commands in every sandbox. Keep it off the network.
- Hermes does not reach the manager yet. See [[AI-Sandboxes]].
- Source docs: `services/aisandbox01/README.md`.
