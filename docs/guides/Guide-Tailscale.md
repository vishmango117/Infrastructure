---
tags: [guide, tailscale, network]
---
# Tailscale

## What it is
Tailscale joins your devices into a private network, a tailnet. Each device gets an address in `100.64.0.0/10` and a MagicDNS name.

## Where it runs
Guests `ai-sandbox-03` and `bastion-01`. Role: `tailscale`. Other guests joined by hand. See [[Guide-Model-Gateway-and-Tailscale]].

## Join with the role
1. Put a reusable auth key in a gitignored vars file (`tailscale_auth_key`), for example a file in `/tmp` with mode 600. Do not put it on the command line.
2. Run: `ansible-playbook playbooks/site.yml --limit bastion_01,ai_sandbox_03 --tags tailscale -e @<vars-file> -e tailscale_serve_target=`.
3. Delete the vars file. A second run needs no key: a guest that is already on the tailnet skips the join.
4. Test: `tailscale ping <tailnet-ip>`, then `ssh -i ~/.ssh/HomeServer/<role> administrator@<guest>.<tailnet>.ts.net`.
- Tailscale accepts traffic on its own interface before `ufw` does. Do not rely on that. Add explicit rules in `host_vars/<host>.yml` for the tailnet range `100.64.0.0/10`: port 22 on every guest, and port 5173 on `ai-sandbox-03`.
- A shell history file keeps a typed `export TS_AUTH_KEY=...` in plain text. Remove that line and expire the key in the admin console when you finish.

## Set up once
1. In the admin console, enable MagicDNS and HTTPS certificates.
2. Create a single-use auth key. Put it in `private.yml` as `tailscale_auth_key`.

## Use it
```sh
tailscale status                    # devices and state
tailscale ip -4                     # this guest's tailnet address
tailscale serve status              # what the guest publishes
sudo tailscale up --auth-key=<key> --hostname=<name> --accept-dns=false   # join by hand
```
- The role publishes one service with `tailscale serve --bg --https=443 <local-url>`. Only tailnet devices reach it.
- The role never uses Funnel. Funnel is public. Turn it off with `tailscale funnel reset`.
- `--accept-dns=false` keeps the guest's own DNS. Other devices still resolve its MagicDNS name.

## Remove a guest
Run `sudo tailscale logout` on the guest. Then delete the machine in the admin console.

## Gotchas
- If `tailscale serve` fails, HTTPS certificates are off for the tailnet.
- The auth key is read only when the guest is not on the tailnet.
- Runbook for the Rakazo guest: [[rakazo]].
