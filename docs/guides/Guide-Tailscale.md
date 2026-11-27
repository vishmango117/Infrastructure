---
tags: [guide, tailscale, network]
---
# Tailscale

## What it is
Tailscale joins your devices into a private network, a tailnet. Each device gets an address in `100.64.0.0/10` and a MagicDNS name.

## Where it runs
Guest `ai-sandbox-03` only. Role: `tailscale`. Other guests joined by hand. See [[Guide-Model-Gateway-and-Tailscale]].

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
