#!/usr/bin/env python3
"""Mint a short-lived Tailscale node auth key and write it as an Ansible vars file.

    printf '%s\\n%s' "<client id>" "<client secret>" | python3 scripts/tailscale-mint-key.py <out-file> [hours]
    printf '%s' "$ADMIN_API_TOKEN" | python3 scripts/tailscale-mint-key.py <out-file> [hours]

Credentials arrive on stdin, never on a command line. Two forms are accepted:
- an OAuth client (two lines: client ID, client secret) limited to the `auth_keys` scope. This is the standing credential: the
  key it mints is tagged `tag:homelab`, because an OAuth client may only mint tagged keys. It is held in the private vault note
  `Security/Tailscale OAuth Client`.
- an admin API token (`tskey-api-...`), for one-off work. It mints an untagged key.
The script asks for one reusable, pre-authorized auth key (default 1 hour), writes `tailscale_auth_key: "<key>"` to <out-file>
with mode 600, and prints only status. Nothing printed contains a credential or the minted key. Delete <out-file> after the
join. See docs/guides/Guide-Tailscale.md.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.tailscale.com/api/v2"
TAG = "tag:homelab"

if len(sys.argv) not in (2, 3):
    sys.exit(__doc__)
out = sys.argv[1]
hours = int(sys.argv[2]) if len(sys.argv) == 3 else 1
lines = [line.strip() for line in sys.stdin.read().splitlines() if line.strip()]


def fail(msg):
    sys.exit(msg)


def post(url, data, headers):
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        fail(f"API refused the request: HTTP {e.code} {e.read().decode()[:200]}")
    except OSError as e:
        fail(f"cannot reach api.tailscale.com from this machine: {type(e).__name__}. Run it from the controller.")


tags = []
if len(lines) == 1 and lines[0].startswith("tskey-api"):
    bearer = lines[0]
elif len(lines) == 2 and lines[1].startswith("tskey-client"):
    form = urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": lines[0], "client_secret": lines[1]})
    bearer = post(API + "/oauth/token", form.encode(), {"Content-Type": "application/x-www-form-urlencoded"}).get("access_token", "")
    if not bearer:
        fail("OAuth token exchange returned no access token")
    tags = [TAG]  # an OAuth client may only mint tagged keys
else:
    fail("refusing: stdin must be a tskey-api admin token, or an OAuth client ID line then its tskey-client secret line")

create = {"reusable": True, "ephemeral": False, "preauthorized": True}
if tags:
    create["tags"] = tags
body = {
    "capabilities": {"devices": {"create": create}},
    "expirySeconds": hours * 3600,
    # The API accepts only letters, digits and hyphens here.
    "description": f"ansible-join-{hours}h-reusable",
}
data = post(API + "/tailnet/-/keys", json.dumps(body).encode(), {"Authorization": "Bearer " + bearer, "Content-Type": "application/json"})
key = data.get("key", "")
if not key.startswith("tskey-auth"):
    fail("API answered without a node auth key")
fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w") as f:
    f.write(f'tailscale_auth_key: "{key}"\n')
print(f"wrote {out} (mode 600); reusable key{' tagged ' + TAG if tags else ''}, expires {data.get('expires')}")
