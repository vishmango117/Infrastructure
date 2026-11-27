---
tags: [guide, opnsense, firewall]
---
# OPNsense and the firewall

## What it is
OPNsense is a firewall and router operating system. It has a web page and an API.

## State today
- Stack `firewall`: the old firewall guest. It is stopped.
- Stack `opnsense`: the new firewall shell, built from scratch. Terraform creates the shell only. The guest is not created yet.
- The new firewall is **not in the network path** until you decide on a design (`opnsense_in_path: false`).

## How it is built
1. Terraform creates the guest shell. The LAN device starts disconnected.
2. You run the installer once from the Proxmox console.
3. You create an API key in the OPNsense web page.
4. You put the key and secret in `ansible/inventory/connection.yml` under `opnsense`.
5. Ansible applies the configuration: `ansible-playbook playbooks/firewall.yml`.

## How Ansible talks to it
- Role `opnsense`, collection `oxlorg.opnsense`.
- It uses the API over HTTPS. There is no SSH.
- The Python interpreter that runs the modules needs `httpx` installed. Set `ansible_python_interpreter` in `connection.yml`.
- Settings are in `group_vars/opnsense.yml`: `opnsense_in_path`, WAN and LAN interface names, aliases, rules.
- `opnsense_savepoint_before_changes: true` makes a savepoint before each change.

## Host firewalls
Every guest also runs **ufw**. See [[Guide-Security-and-Scanning]].

## Gotchas
- A fresh install has a self-signed certificate. `opnsense_ssl_verify` is false until you pin it.
- Do not put the firewall in the path before you have a tested way back in.
- Recovery order: the firewall comes before DNS. See [[recovery-runbook]].
