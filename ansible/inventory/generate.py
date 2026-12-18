#!/usr/bin/env python3
"""Generate the private Ansible inventory from the Terraform Stacks.

Reads each Stack's state (read-only, `terraform show -json`) and writes
inventory/hosts.yml with one group per Role. The output is gitignored.

Address for a host, first match wins:
  1. the static address in the guest's cloud-init settings (cloud-init shape),
  2. the first private IPv4 address the guest agent reported,
  3. inventory/addresses.yml  ({host: address}, gitignored).

Connection settings (user, key) come from inventory/connection.yml
(gitignored), keyed by group name; see connection.example.yml.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
STACKS = ROOT / "terraform" / "homelab" / "stacks"
INV = Path(__file__).resolve().parent

# Stack directory -> Ansible group. Appliance guests, templates and the NAS are not configured by Ansible.
# The firewall is configured over its API, not over SSH, so it sits outside standard_vms and live_vms.
API_GROUPS = {"opnsense"}

ROLE_GROUPS = {
    "opnsense": "opnsense",
    "coreservices": "coreservices",
    "gameservices": "gameservices",
    "dns": "dns",
    "remote-access": "remote_access",
    "finance": "finance",
    "controller": "controller",
    "data-platform": "data_platform",
    "dev-sandbox": "dev_sandbox",
    "k3s-main": "k3s_main",
    "cs-test": "cs_test",
    "ai-sandbox": "ai_sandbox",
    "ai-sandbox-01": "ai_sandbox",
    "ai-sandbox-02": "ai_sandbox",
    "ai-sandbox-03": "ai_sandbox",
    "bastion": "bastion",
    "pbs": "pbs",
    "keycloak": "keycloak",
    "monitoring": "monitoring",
}
EXCLUDED = {"firewall", "windows-desktop", "templates", "templates-second-node"}
# Guests that hold no data of their own and are rebuilt freely, so they are not protected as Live VMs.
# monitoring keeps 30 days of metrics, which are rebuilt by scraping again; it is not a Live VM.
TEST_GROUPS = {"cs_test", "bastion", "monitoring"}
# Role categories. Core is production infrastructure; auxiliary is expedient and may be off.
AUXILIARY_GROUPS = {"cs_test", "dev_sandbox", "ai_sandbox"}
PRIVATE = re.compile(r"^(192\.168\.|10\.|172\.(1[6-9]|2\d|3[01])\.)")


def load(path):
    return yaml.safe_load(path.read_text()) or {} if path.exists() else {}


def vms(stack_dir):
    out = subprocess.run(["terraform", "show", "-json"], cwd=stack_dir, capture_output=True, text=True)
    if out.returncode != 0 or not out.stdout.strip():
        return []
    found = []

    def walk(module):
        for res in module.get("resources", []):
            if res["type"] == "proxmox_virtual_environment_vm":
                found.append(res["values"])
        for child in module.get("child_modules", []):
            walk(child)

    walk(json.loads(out.stdout).get("values", {}).get("root_module", {}))
    return found


def address(values, overrides, host):
    for init in values.get("initialization") or []:
        for cfg in init.get("ip_config") or []:
            for v4 in cfg.get("ipv4") or []:
                addr = (v4.get("address") or "").split("/")[0]
                if addr and addr != "dhcp":
                    return addr
    for iface in values.get("ipv4_addresses") or []:
        for addr in iface or []:
            if PRIVATE.match(addr) and not addr.startswith("172."):
                return addr
    return overrides.get(host)


def slug(name):
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def main():
    overrides = load(INV / "addresses.yml")
    connection = load(INV / "connection.yml")
    groups, warnings = {}, []
    for stack_dir in sorted(STACKS.iterdir()):
        stack = stack_dir.name
        if stack.startswith("_") or stack in EXCLUDED or stack not in ROLE_GROUPS:
            continue
        group = ROLE_GROUPS[stack]
        for values in vms(stack_dir):
            host = slug(values["name"])
            addr = address(values, overrides, host)
            if not addr:
                warnings.append(f"{host}: no address; add it to inventory/addresses.yml")
                continue
            hostvars = {
                "ansible_host": addr,
                "proxmox_vm_id": values["vm_id"],
                "proxmox_node": values["node_name"],
                "vm_category": "auxiliary" if group in AUXILIARY_GROUPS else "core",
            }
            for key in (group, *( ["k3s_server" if "control-plane" in (values.get("tags") or []) else "k3s_agent"] if group == "k3s_main" else [])):
                hostvars.update({k: v for k, v in (connection.get(key) or {}).items()})
            groups.setdefault(group, {})[host] = hostvars
            if group == "k3s_main":
                sub = "k3s_server" if "control-plane" in (values.get("tags") or []) else "k3s_agent"
                groups.setdefault(sub, {})[host] = None

    children = {}
    for name, hosts in sorted(groups.items()):
        if name in ("k3s_server", "k3s_agent"):
            continue
        children[name] = {"hosts": hosts}
    for sub in ("k3s_server", "k3s_agent"):
        if sub in groups:
            children[sub] = {"hosts": {h: None for h in groups[sub]}}
    ssh_groups = [g for g in children if g not in (*("k3s_server", "k3s_agent"), *sorted(API_GROUPS))]
    # Existing guests the plan must not change for real: every SSH Role except the rebuilt k3s nodes.
    live_roles = [g for g in ssh_groups if g not in ("k3s_main", *TEST_GROUPS)]
    inventory = {"all": {"children": {"standard_vms": {"children": {g: None for g in ssh_groups}}, "live_vms": {"children": {g: None for g in live_roles}}, **children}}}
    target = INV / "hosts.yml"
    target.write_text("# Generated by inventory/generate.py. Private: do not commit.\n" + yaml.safe_dump(inventory, sort_keys=True))
    print(f"wrote {target.relative_to(ROOT)}: " + ", ".join(f"{g}={len(h['hosts'])}" for g, h in children.items()))
    for w in warnings:
        print("warning:", w, file=sys.stderr)


if __name__ == "__main__":
    main()
