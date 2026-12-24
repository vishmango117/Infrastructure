---
tags: [guide, ansible]
---
# Ansible

## What it is
Ansible connects to guests over SSH and makes them match a description (playbooks and roles). It changes only what differs, so a second run should change nothing.

## How it is organised
- `ansible/inventory/`: `generate.py`, `connection.yml`, `group_vars/`, `host_vars/`, generated `hosts.yml`.
- `ansible/playbooks/`: `site.yml` (everything), `baseline.yml`, `firewall.yml`, `k3s.yml`.
- `ansible/roles/`: see [[Ansible-Roles]].
- `ansible/ansible.cfg`: inventory path, role path, host-key checking on, SSH pipelining.

## Where to run it
Run Ansible **from the controller guest**. It has the per-Role keys and a copy of the repository **without git**. The inventory generator needs Terraform state, which lives on the operator machine. So the flow is:
1. On the operator machine: `python3 ansible/inventory/generate.py`.
2. Copy changed files to the controller:
   `rsync -a -e "ssh -i <controller-key>" ansible/ administrator@<controller-ip>:Projects/Infrastructure/ansible/`
3. On the controller: `cd ~/Projects/Infrastructure/ansible && ansible-playbook playbooks/site.yml --limit <host> --diff`

## Install on the operator machine (if needed)
```sh
python3 -m venv ~/venvs/ansible
~/venvs/ansible/bin/pip install ansible-core ansible-lint
~/venvs/ansible/bin/ansible-galaxy collection install -r ansible/requirements.yml
```
Collections: `community.general`, `ansible.posix`, `community.docker`, `oxlorg.opnsense`.

## Everyday commands
```sh
ansible-inventory --graph                  # groups and hosts
ansible-inventory --host <host>            # all variables of one host
ansible-playbook playbooks/site.yml --limit <host> --check --diff   # dry run
ansible-playbook playbooks/site.yml --limit <host> --diff           # real run
ansible-playbook playbooks/site.yml --limit <host> -e live_apply=true   # real run on a Live VM group
ansible-playbook playbooks/baseline.yml --tags admin --limit standard_vms --ask-become-pass
```

## Rules that protect you
- A **Live VM** (a hand-built guest) refuses a real run unless `-e live_apply=true`. Run `--check --diff` first.
- Work one guest at a time. Never reset a host firewall.
- A new guest runs twice. The second run must report `changed=0`.
- Host variables beat group variables. Hermes variables (`hermes_agent_*`) sit in `host_vars/ai_sandbox_01.yml` for that reason.
- Secrets use `no_log: true`. Use `-vvv` with care.

## Gotchas found here
- A rebuilt guest changes its SSH host key: run `ssh-keygen -R <ip>`.
- Files that the service edits itself (Hermes `config.yaml` and `.env`) use `force: false`. Ansible seeds them once. Delete the file to seed again.
- The `ufw` task only adds rules. Remove an old rule by hand: `sudo ufw --force delete allow from <cidr> to any port <port> proto tcp`.
- `ansible_connection` for OPNsense is local. It talks to the firewall through its API.

More: [[ansible]], [[Provisioning-Pipeline]].
