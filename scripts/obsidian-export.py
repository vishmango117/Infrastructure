#!/usr/bin/env python3
"""Export the live estate, its credentials and the docs into an Obsidian vault folder.

    OBSIDIAN_DIR="<vault>/Projects/Infrastructure" python3 scripts/obsidian-export.py

Writes <dir>/Deployed/VM-List.md (the record of every guest with VM ID, LAN and Tailscale address),
<dir>/Deployed/DNS-Records.md (the DNS masterlist: a Deployed table and a Planned table) and
<dir>/Deployed/Current-Deployment.md (the guests plus SSH commands, service logins and tokens). All three notes hold LIVE ADDRESSES and the last holds LIVE SECRETS, so the script refuses a target inside this
repository, and refuses to write anything when Proxmox is unreachable (so a stale run never overwrites good data). It also copies docs/*.md to <dir>/Reference/ and docs/guides/*.md to <dir>/Guides/.
It never reads docs/private/ and never copies a private key (only the key file path).
"""
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
STACKS = ROOT / "terraform" / "homelab" / "stacks"
INV = ROOT / "ansible" / "inventory"
out = Path(os.environ.get("OBSIDIAN_DIR") or sys.exit("set OBSIDIAN_DIR")).resolve()
if out == ROOT or ROOT in out.parents:
    sys.exit("refusing: OBSIDIAN_DIR is inside the repository, and the note holds live credentials")


def load(path):
    return yaml.safe_load(path.read_text()) or {} if path.exists() else {}


def tfvar(stack, key):
    f = STACKS / stack / "terraform.tfvars"
    m = re.search(rf'^{key}\s*=\s*"(.*)"', f.read_text(), re.M) if f.exists() else None
    return m.group(1) if m else None


def api(endpoint, token, path):
    # shortcut: curl -k because the nodes use self-signed certificates; fine on the LAN
    res = subprocess.run(["curl", "-sk", "-m", "10", "-H", f"Authorization: PVEAPIToken={token}",
                          endpoint.rstrip("/") + "/api2/json" + path], capture_output=True, text=True)
    try:
        return json.loads(res.stdout).get("data")
    except ValueError:
        return None


def proxmox():
    """(endpoint, token, {vm_id: status}) from the first Stack whose credentials work."""
    tried = set()
    for stack in sorted(p.name for p in STACKS.iterdir()):
        endpoint, token = tfvar(stack, "pm_endpoint"), tfvar(stack, "pm_api_token")
        if not (endpoint and token) or (endpoint, token) in tried:
            continue  # the Stacks share a few endpoints; one timeout per distinct pair is enough
        tried.add((endpoint, token))
        data = api(endpoint, token, "/cluster/resources?type=vm")
        if data:
            return endpoint, token, {d["vmid"]: d["status"] for d in data}
    return None, None, {}


def agent_ips(endpoint, token, node, vm_id):
    """(lan, tailscale, agent_ok) from the guest agent's network interfaces."""
    data = api(endpoint, token, f"/nodes/{node}/qemu/{vm_id}/agent/network-get-interfaces")
    lan = ts = None
    for nic in ((data or {}).get("result") or []):
        for ip in nic.get("ip-addresses", []):
            if ip.get("ip-address-type") != "ipv4":
                continue
            if nic["name"].startswith("tailscale"):
                ts = ip["ip-address"]
            elif re.match(r"(eth|ens|enp)", nic["name"]):
                lan = lan or ip["ip-address"]
    return lan, ts, bool(data)


def cell(value):
    return str(value).replace("|", "\\|")


def secret(value):
    return "(not set)" if value in (None, "", "replace-me") else cell(value)


def tailnet_peers():
    """[{name, ip, os, online}] from `tailscale status`, or None when Tailscale does not answer."""
    res = subprocess.run(["tailscale", "status", "--json"], capture_output=True, text=True)
    try:
        status = json.loads(res.stdout)
    except ValueError:
        return None
    return [{"name": p["HostName"], "ip": (p.get("TailscaleIPs") or ["?"])[0], "os": p.get("OS"),
             "online": bool(p.get("Online"))} for p in [status["Self"], *status.get("Peer", {}).values()]]


def vm_list_lines(rows, peers, stamp):
    """Markdown for the VM record. A guest the agent cannot answer for gets its Tailscale address from the
    tailnet by device name: exact match first, else the longest device name that prefixes the guest name and
    is not followed by a digit (so `aisandbox` never matches `ai-sandbox-02`)."""
    norm = lambda n: re.sub(r"[^a-z0-9]", "", n.lower())
    named = [(norm(p["name"]), p) for p in peers or [] if p["os"] not in ("iOS", "android")]

    def by_name(guest):
        g = norm(guest)
        exact = [p for n, p in named if n == g]
        if exact:
            return exact[0]
        prefix = [(len(n), p) for n, p in named if len(n) >= 5 and g.startswith(n) and not g[len(n)].isdigit()]
        return max(prefix, key=lambda t: t[0])[1] if prefix else None

    lines = ["---", "tags: [infrastructure, generated, private]", f"updated: {stamp}", "---", "# VM list", "",
             "> **PRIVATE. Live addresses.** Generated by `scripts/obsidian-export.py`. Do not edit by hand.", "",
             "| Guest | Role (Stack) | VM ID | Node | Power | LAN IP | Tailscale IP |", "|---|---|---:|---|---|---|---|"]
    matched = False
    for r in sorted(rows, key=lambda r: (r["vm_id"] is None, r["vm_id"] or 0)):
        ts = r["ts"]
        if ts in ("agent off", "not running"):
            peer = None if r["power"] == "not in Proxmox" else by_name(r["guest"])  # a dead guest owns no address
            if peer:
                ts, matched = f"{peer['ip']} *{' (offline)' if not peer['online'] else ''}", True
            else:
                ts = "none known" if ts == "not running" else "unknown (agent off)"
        lines.append(f"| {r['guest']} | {r['stack']} | {r['vm_id'] if r['vm_id'] is not None else ''} | {r['node']} | "
                     f"{r['power']} | {r['lan']} | {ts} |")
    lines += ["", "Running guests show the address the guest agent reports. Other guests show the configured address."]
    if matched:
        lines.append("`*` The guest agent could not answer, so the address comes from the tailnet device with the same name.")
    lines += ["`not in Proxmox` means the Stack state names a guest that no longer exists, so the state is stale.",
              "Full tailnet device list: [[Current-Deployment]].", ""]
    return lines


endpoint, token, power = proxmox()
if not power:
    sys.exit("refusing: Proxmox is unreachable. Join the home network or start Tailscale, then run again. Nothing was written.")
peers = tailnet_peers()
inventory = load(INV / "hosts.yml").get("all", {}).get("children", {})
by_id = {v["proxmox_vm_id"]: {**v, "host": h} for g in inventory.values()
         for h, v in (g.get("hosts") or {}).items() if v and "proxmox_vm_id" in v}

rows = []
for stack in sorted(STACKS.iterdir()):
    state = stack / "terraform.tfstate"
    if stack.name.startswith("_") or not state.exists():
        continue
    main = (stack / "main.tf").read_text()
    shape = (re.search(r"modules/(vm-[a-z]+)", main) or [None, "custom"])[1]
    for res in json.loads(state.read_text()).get("resources", []):
        if res.get("type") != "proxmox_virtual_environment_vm":
            continue
        a = res["instances"][0]["attributes"]
        vm_id = a["vm_id"]
        status = power.get(vm_id, "not in Proxmox" if power else "unknown")
        lan, ts, agent = agent_ips(endpoint, token, a["node_name"], vm_id) if status == "running" else (None, None, False)
        inv = by_id.get(vm_id, {})
        if ts:
            tailscale = ts
        elif status == "running":
            tailscale = "none" if agent else "agent off"
        else:
            tailscale = "not running"
        rows.append({
            "stack": stack.name, "guest": a["name"], "vm_id": vm_id,
            "kind": "template" if a.get("template") else shape,
            "node": "pve" if a["node_name"] == "pve" else "second node",
            "cores": (a.get("cpu") or [{}])[0].get("cores"),
            "mem": (a.get("memory") or [{}])[0].get("dedicated"),
            "disk": sum(d.get("size") or 0 for d in a.get("disk") or []),
            "power": status, "lan": lan or inv.get("ansible_host") or "unknown", "ts": tailscale, "inv": inv})


def ssh_read(host_vars, command):
    key = os.path.expanduser(host_vars.get("ansible_ssh_private_key_file", ""))
    if not (host_vars.get("ansible_user") and key):
        return ""
    res = subprocess.run(["ssh", "-i", key, "-o", "BatchMode=yes", "-o", "ConnectTimeout=8",
                          "-o", "StrictHostKeyChecking=accept-new",
                          f"{host_vars['ansible_user']}@{host_vars['ansible_host']}", command],
                         capture_output=True, text=True, timeout=40)
    return res.stdout if res.returncode == 0 else ""


def lan_of(stack):
    return next((r["lan"] for r in rows if r["stack"] == stack), "unknown")


private = load(INV / "group_vars" / "all" / "private.yml")
connection = load(INV / "connection.yml")
hermes = load(INV / "host_vars" / "ai_sandbox_02.yml")
dsh = {}
dsh_host = next((r["inv"] for r in rows if r["stack"] == "ai-sandbox-01"), {})
for line in ssh_read(dsh_host, "sudo sh -c 'for f in client-token sso-admin-password sso-operator-password; "
                               "do printf \"%s=\" $f; cat /opt/dsh/credentials/$f; echo; done'").splitlines():
    name, _, value = line.partition("=")
    dsh[name] = value
on_guest = lambda name: dsh.get(name) or f"(read /opt/dsh/credentials/{name} on the guest)"

lines = [
    "---", "tags: [infrastructure, generated, private]", f"updated: {date.today()}", "---",
    "# Current deployment", "",
    "> **PRIVATE. Contains live credentials and addresses.** Generated by `scripts/obsidian-export.py`. Do not edit by hand.",
    "> Never copy this note into the repository, a chat or an issue. The script refuses to write inside the repository.", "",
    "## Guests", "",
    "| Role (Stack) | Guest | Shape | Node | Cores | Memory MB | Disk GB | Power | LAN IP | Tailscale IP |",
    "|---|---|---|---|---:|---:|---:|---|---|---|",
]
lines += [f"| {r['stack']} | {r['guest']} | {r['kind']} | {r['node']} | {r['cores']} | {r['mem']} | {r['disk']} | "
          f"{r['power']} | {r['lan']} | {r['ts']} |" for r in rows]
lines += ["", "Running guests show the address the guest agent reports. Other guests show the configured address.",
          "`not in Proxmox` means the Stack state names a guest that no longer exists, so the state is stale.",
          "`agent off` means the guest agent does not answer, so a Tailscale address cannot be read.", ""]

lines += ["## SSH", "", "| Guest | Command | Private key file |", "|---|---|---|"]
for r in rows:
    v = r["inv"]
    if v.get("ansible_user") and v.get("ansible_ssh_private_key_file"):
        lines.append(f"| {r['guest']} | `ssh -i {v['ansible_ssh_private_key_file']} {v['ansible_user']}@{r['lan']}` | "
                     f"`{v['ansible_ssh_private_key_file']}` |")
lines += ["", "Only guests with a key in `ansible/inventory/connection.yml` appear. Key contents are never recorded.", ""]

hermes_lan, dsh_lan = lan_of("ai-sandbox-02"), lan_of("ai-sandbox-01")
creds = [
    ("Proxmox API", endpoint, "API token", endpoint and tfvar("ai-sandbox-02", "pm_api_token"), "`terraform.tfvars` in each Stack"),
    ("Hermes dashboard", f"http://{hermes_lan}:9119", hermes.get("hermes_dashboard_username"),
     private.get("hermes_dashboard_password"), "`private.yml` `hermes_dashboard_password`"),
    ("Hermes dashboard session secret", "", "", private.get("hermes_dashboard_secret"), "`private.yml` `hermes_dashboard_secret`"),
    ("Hermes API server key (off by default)", f"http://{hermes_lan}:8642", "bearer", private.get("hermes_api_server_key"),
     "`private.yml` `hermes_api_server_key`"),
    ("Model gateway (strata)", private.get("dsh_strata_base_url"), "bearer", private.get("dsh_strata_api_key"),
     "`private.yml` `dsh_strata_api_key`"),
    ("Hermes model key (same gateway)", "", "bearer", private.get("hermes_model_api_key"), "`private.yml` `hermes_model_api_key`"),
    ("DSH web UI (SSO)", f"http://{dsh_lan}:8443", "operator", on_guest("sso-operator-password"), "`/opt/dsh/credentials/sso-operator-password`"),
    # A Keycloak administrator login is never exported (change keycloak-central-sso): only where it lives.
    ("Keycloak admin (DSH)", f"http://{dsh_lan}:18081", "admin", "(not exported)", "`/opt/dsh/credentials/sso-admin-password` on the guest"),
    ("DSH sandbox manager (not published)", "port 8600 on the net-control network, inside ai-sandbox-01", "bearer", on_guest("client-token"),
     "`/opt/dsh/credentials/client-token`"),
    ("k3s join token", "", "", private.get("k3s_token"), "`private.yml` `k3s_token`"),
    ("NAS SMB", private.get("media_mounts_server"), private.get("media_mounts_username"),
     private.get("media_mounts_password"), "`private.yml` `media_mounts_*`"),
    ("OPNsense API", "", (connection.get("opnsense") or {}).get("opnsense_api_key"),
     (connection.get("opnsense") or {}).get("opnsense_api_secret"), "`connection.yml` `opnsense`"),
]
lines += ["## Logins and tokens", "", "| Service | URL | Username | Password or token | Source |", "|---|---|---|---|---|"]
lines += [f"| {c[0]} | {cell(c[1] or '')} | {cell(c[2] or '')} | {secret(c[3])} | {c[4]} |" for c in creds]
lines += ["", "The source column names where each value really lives. Change it there first, then run the export again.", ""]

if peers is not None:
    lines += ["## Tailnet devices", "", "| Device | Tailscale IP | OS | Online |", "|---|---|---|---|"]
    lines += [f"| {p['name']} | {p['ip']} | {p['os']} | {'yes' if p['online'] else 'no'} |" for p in peers]
    lines += ["", "Tailscale is installed by hand on a guest. No Ansible role installs it.", ""]
else:
    lines += ["## Tailnet devices", "", "`tailscale status` did not answer on this machine.", ""]

(out / "Deployed").mkdir(parents=True, exist_ok=True)
(out / "Deployed" / "Current-Deployment.md").write_text("\n".join(lines))
(out / "Deployed" / "VM-List.md").write_text("\n".join(vm_list_lines(rows, peers, date.today())))

dns_private = load(INV / "group_vars" / "dns" / "private.yml")
dns_records = load(INV / "group_vars" / "dns" / "records.yml")
records = dns_records.get("dns_custom_records") or []
planned = dns_records.get("dns_planned_records") or []
domain = dns_private.get("adguard_domain") or private.get("compose_services_domain")
dns_lines = [
    "---", "tags: [infrastructure, generated, private]", f"updated: {date.today()}", "---",
    "# DNS records", "",
    "> **PRIVATE. Live addresses.** Generated by `scripts/obsidian-export.py`. Do not edit by hand.",
    "> Only `dns_custom_records` and `dns_planned_records` in `ansible/inventory/group_vars/dns/records.yml`"
    " are the source. Run the playbook after a change.",
    "",
    "## Deployed",
    "",
    "| Host | Target | LAN name | LAN IP | Tailscale name | Tailscale IP |",
    "|---|---|---|---|---|---|",
]
for r in records:
    name = f"{r['host']}.{domain}"
    ts_name = f"{r['host']}.ts.{domain}" if r.get("ts_ip") else ""
    dns_lines.append(f"| {cell(r['host'])} | {cell(r.get('target') or '')} | {cell(name)} | {cell(r['lan_ip'])} | "
                     f"{cell(ts_name)} | {cell(r.get('ts_ip') or '')} |")
dns_lines += [
    "",
    "LAN callers receive the LAN address; tailnet callers receive the Tailscale address for records that have one.",
    "",
    "## Planned (never served)",
    "",
    "| Host | Target | LAN IP | Tailscale IP |",
    "|---|---|---|---|",
]
for r in planned:
    dns_lines.append(f"| {cell(r['host'])} | {cell(r.get('target') or '')} | {cell(r.get('lan_ip') or '')} | "
                     f"{cell(r.get('ts_ip') or '')} |")
dns_lines += [
    "",
    "Planned rows never resolve on any resolver. Promote one by moving it into `dns_custom_records`"
    " and running the playbook.", "",
]
(out / "Deployed" / "DNS-Records.md").write_text("\n".join(dns_lines))

copied = 0
for src, dest in (("docs", "Reference"), ("docs/guides", "Guides")):
    files = sorted((ROOT / src).glob("*.md"))


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _strings(v)


# Change keycloak-central-sso: the Keycloak guest's secrets (admin, database and the realm users' temporary
# passwords, the owner's email) must never reach a generated note. Refuse, and remove the notes, if one does.
_kc_private = load(INV / "group_vars" / "keycloak" / "private.yml")
_kc_secrets = {s for s in _strings(_kc_private) if len(s) >= 8 and s not in ("replace-me",)}
if _kc_secrets:
    for _note in (out / "Deployed").glob("*.md"):
        _text = _note.read_text()
        if any(s in _text for s in _kc_secrets):
            _note.unlink()
            sys.exit(f"refusing: {_note.name} carried a value from group_vars/keycloak/private.yml; the note was removed")
    if files:
        (out / dest).mkdir(exist_ok=True)
        for f in files:
            shutil.copyfile(f, out / dest / f.name)
        copied += len(files)
print(f"wrote {len(rows)} guests and {copied} docs to {out}")
