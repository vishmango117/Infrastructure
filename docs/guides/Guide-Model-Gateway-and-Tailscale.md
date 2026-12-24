---
tags: [guide, strata, lmstudio, tailscale, models]
---
# Model gateway, LM Studio and Tailscale

## Strata (the model gateway)
- A service on a LAN workstation. It speaks the OpenAI API at `http://<gateway-host>:47832/v1`.
- Models: list them with `curl -H "Authorization: Bearer <key>" <base-url>/models`.
- The key is `dsh_strata_api_key` in `private.yml`. Hermes uses the same value as `hermes_model_api_key`.
- Hermes uses provider `custom` with this base URL. DSH sandbox SB5 uses it through a forwarder.
- The gateway accepts reasoning effort as `low`, `high`, `max` or a number from 1 to 100. It rejects `medium`.

## LM Studio
- DSH sandbox SB1 can call an LM Studio server on port 1234 (`INFERENCE_HOST`).
- LM Studio binds to loopback by default. Start it for the network: `lms server start --bind 0.0.0.0`.
- Without a reachable LM Studio, the DSH stack runs but model calls fail.

## Tailscale
- Tailscale is a private network between your devices (a tailnet). Addresses come from the carrier-grade NAT range.
- The `tailscale` role installs it on `ai-sandbox-03`, `bastion-01`, the two DNS resolvers (`dns_01`, `dns_02`) and the media guest (`rocinante_mediaservices`). Other guests got it by hand.
- List devices: `tailscale status`. A guest's own address: `tailscale ip -4`.
- Split DNS: the tailnet's internal domain points at the two DNS resolvers' Tailscale addresses (a manual admin-console setting), so `<host>.<domain>` resolves off the home LAN. The resolvers run with `tailscale_accept_dns: false`, so they never loop into MagicDNS.
- Away from home, the controller is reached by the Mac's own Tailscale client (`ssh ts-azuredragon`, or `ssh <controller>.<domain>` once Split DNS answers on the Mac). The on-demand Tailscale container (`tailscale-b-ondemand`, userspace mode, SOCKS5 on loopback port 1055, single-use one-hour key from the OAuth client named by `TS_PVE_ACCESS_CLIENTID` / `TS_PVE_ACCESS_CLIENTSECRET` in the operator profile `.env`) joins a different tailnet and reaches only the Proxmox host: it cannot resolve the home domain or route to the controller on its own.
- `services/aisandbox01/scripts/tailnet-forward.sh` forwards a local port to a tailnet address. Containers then reach a tailnet service without their own Tailscale node.
  ```sh
  TAILNET_TARGET=<tailnet-ip>:<port> LISTEN_PORT=<port> scripts/tailnet-forward.sh
  ```
- The Squid proxy denies that range, so sandboxes cannot reach the tailnet.
- Current addresses are in the Obsidian note `Current-Deployment`.

## Gotchas
- On macOS, run the forwarder with `/usr/bin/python3`. The application firewall drops listeners from other interpreters. It looks like a refusal.
- A guest that does not answer the guest agent shows `agent off` in the export. Its Tailscale address cannot be read that way.
