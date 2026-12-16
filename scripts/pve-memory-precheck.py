#!/usr/bin/env python3
"""Refuse to create a guest when a Proxmox node has too little free memory.

    PVE_ENDPOINT=https://<node>:8006 PVE_API_TOKEN='<user>@<realm>!<name>=<secret>' \
        python3 scripts/pve-memory-precheck.py --node <node> [--need-gib 2.5]

The token needs Sys.Audit and VM.Audit (the read-only `PVEAuditor` role is enough, for example the
monitoring exporter's token). Instead of a token, PVE_USER and PVE_PASSWORD log in for a ticket.
The vm-cloudinit module turns ballooning off, so a new guest holds its whole allocation: the node
must keep some memory after the guest starts. Exit 0 = enough, 1 = refused, 2 = could not check.
Nothing is printed from the credentials.
"""
import argparse
import json
import os
import ssl
import sys
import urllib.parse
import urllib.request

GIB = 1024 ** 3
ap = argparse.ArgumentParser()
ap.add_argument("--node", required=True)
ap.add_argument("--need-gib", type=float, default=2.5,
                help="free memory required on the node, in GiB (default 2.5: a 2 GiB guest plus 0.5 GiB margin)")
args = ap.parse_args()

endpoint = os.environ.get("PVE_ENDPOINT") or sys.exit("set PVE_ENDPOINT")
base = endpoint.rstrip("/") + "/api2/json"
ctx = ssl.create_default_context()
ctx.check_hostname = False  # the nodes use self-signed certificates; fine on the LAN
ctx.verify_mode = ssl.CERT_NONE
headers = {}
if os.environ.get("PVE_API_TOKEN"):
    headers["Authorization"] = "PVEAPIToken=" + os.environ["PVE_API_TOKEN"]
elif os.environ.get("PVE_USER") and os.environ.get("PVE_PASSWORD"):
    data = urllib.parse.urlencode({"username": os.environ["PVE_USER"], "password": os.environ["PVE_PASSWORD"]}).encode()
    try:
        tic = json.load(urllib.request.urlopen(base + "/access/ticket", data=data, context=ctx, timeout=10))["data"]["ticket"]
    except Exception as e:  # noqa: BLE001
        print(f"could not log in: {type(e).__name__}")
        sys.exit(2)
    headers["Cookie"] = "PVEAuthCookie=" + tic
else:
    sys.exit("set PVE_API_TOKEN, or PVE_USER and PVE_PASSWORD")


def get(path):
    req = urllib.request.Request(base + path, headers=headers)
    return json.load(urllib.request.urlopen(req, context=ctx, timeout=10))["data"]


try:
    mem = get(f"/nodes/{args.node}/status")["memory"]
    guests = [r for r in get("/cluster/resources?type=vm") if r.get("node") == args.node]
except Exception as e:  # noqa: BLE001
    print(f"could not read node {args.node}: {type(e).__name__}: {e}")
    sys.exit(2)

free = mem["free"] / GIB
print(f"node {args.node}: {mem['used'] / GIB:.1f} of {mem['total'] / GIB:.1f} GiB used, {free:.1f} GiB free, "
      f"{args.need_gib:.1f} GiB needed")
if free >= args.need_gib:
    print("OK: enough free memory")
    sys.exit(0)
print("REFUSED: not enough free memory. Running guests on this node by allocated memory:")
for g in sorted((g for g in guests if g.get("status") == "running"), key=lambda g: -g.get("maxmem", 0)):
    print(f"  {g.get('name', '?'):<30} {g.get('maxmem', 0) / GIB:5.1f} GiB")
sys.exit(1)
