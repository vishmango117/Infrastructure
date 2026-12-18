---
tags: [guide, tailscale, network]
---
# Tailscale

## What it is
Tailscale joins your devices into a private network, a tailnet. Each device gets an address in `100.64.0.0/10` and a MagicDNS name.

## Where it runs
Guests `ai-sandbox-03`, `bastion-01`, `monitoring-01` and `keycloak-01` (plus the resolvers and the media guest). Role: `tailscale`. On `keycloak-01` Tailscale is for reach and SSH only (host name `keycloak`): nothing is published with `tailscale serve` or Funnel, and the machine and the tailnet must never be renamed, because Keycloak's own name is `sso.<home domain>`, not a tailnet name (`keycloak.md`). Other guests joined by hand. See [[Guide-Model-Gateway-and-Tailscale]].

## Join with the role
1. Put a reusable auth key in a gitignored vars file (`tailscale_auth_key`), for example a file in `/tmp` with mode 600. Do not put it on the command line.
2. Run: `ansible-playbook playbooks/site.yml --limit bastion_01,ai_sandbox_03 --tags tailscale -e @<vars-file> -e tailscale_serve_target=`.
3. Delete the vars file. A second run needs no key: a guest that is already on the tailnet skips the join.
4. Test: `tailscale ping <tailnet-ip>`, then `ssh -i ~/.ssh/HomeServer/<role> administrator@<guest>.<tailnet>.ts.net`.
- Tailscale accepts traffic on its own interface before `ufw` does. Do not rely on that. Add explicit rules in `host_vars/<host>.yml` for the tailnet range `100.64.0.0/10`: port 22 on every guest, and port 5173 on `ai-sandbox-03`.
- A shell history file keeps a typed `export TS_AUTH_KEY=...` in plain text. Remove that line and expire the key in the admin console when you finish.

## Mint a join key (standing OAuth client)
The role needs a node auth key (`tskey-auth-...`). A key cannot be typed from memory and an admin API token (`tskey-api-...`) cannot join a node: Tailscale answers "key cannot be used for node auth". Mint a short-lived auth key instead.

**Standing credential: the OAuth client `homelab-auth-keys`.** It has the `auth_keys` scope only (it can mint node keys and nothing else), is bound to `tag:homelab` and does not expire. Its client ID and secret are in the private vault note `Security/Tailscale OAuth Client`, never in the repository. The ACL gives `tag:homelab` the owner `autogroup:admin`. A node joined with a tagged key becomes a tagged device, which the ACL treats by tag, not by your user: check the ACL grants the access you expect.

1. Run `scripts/tailscale-mint-key.py` **on the controller**, which reaches `api.tailscale.com` (some networks block it). The client ID and secret travel on stdin (two lines) and the key lands in a mode-600 vars file:
   ```sh
   scp scripts/tailscale-mint-key.py <controller>:/tmp/
   printf '%s\n%s' "<client id>" "<client secret>" | ssh <controller> 'umask 077; python3 /tmp/tailscale-mint-key.py /tmp/ts-vars.yml 2; rm -f /tmp/tailscale-mint-key.py'
   ```
   The key is reusable, pre-authorized, not ephemeral, tagged `tag:homelab` and valid for the hours given (second argument). The API accepts only letters, digits and hyphens in the key description.
   For one-off work the script also accepts an admin API token (`tskey-api-...`) on stdin and then mints an untagged key. Admin tokens carry full access and expire: prefer the OAuth client.
2. Join with the role, then delete the file whatever the result:
   ```sh
   ssh <controller> 'cd ~/Projects/Infrastructure/ansible && ansible-playbook playbooks/site.yml --limit <hosts> --tags tailscale -e @/tmp/ts-vars.yml -e live_apply=true; rm -f /tmp/ts-vars.yml'
   ```
3. If you used an admin API token, revoke it in the admin console when the session ends. An exported token stays valid until it expires. Rotate the OAuth client in Settings, OAuth clients, if the vault is ever exposed.
- The token belongs to **one tailnet**. A guest joins the tailnet whose token minted its key. Check `tailscale status --json` (`MagicDNSSuffix`) before and after: guests in one tailnet cannot reach guests in another, and Split DNS applies per tailnet.
- Tailnet nodes that cannot be reached over SSH (a stale host key or a rejected key) need a manual `sudo tailscale up --auth-key=file:/path` from the Proxmox console, with the key written to a mode-600 file first.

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
