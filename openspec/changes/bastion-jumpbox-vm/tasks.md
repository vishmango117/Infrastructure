# Tasks

## 1. Prerequisites and inputs

- [ ] 1.1 Confirm the prerequisites: `modules/vm-cloudinit`, Golden image template `9003` on the second node (read it from an existing the second node Stack's `terraform.tfvars`), `ansible/inventory/generate.py`, the `tailscale` role in `ansible/roles/`, the controller's LAN address, and a free LAN address and VM ID. Verify by listing the Stacks, running `terraform plan` in one the second node Stack, and checking the address and ID against `hosts.yml`.
- [ ] 1.2 Add `**/inventory/credentials/` to `.gitignore` and add `ansible/inventory/host_vars/bastion_01.example.yml` with placeholder values for `bastion_pathways` (device names, ports, one address override), `bastion_controller_address`, `bastion_lockdown: false`, `baseline_admin_password_managed: true`, `baseline_ssh_from`, `baseline_ssh_interface` and `tailscale_hostname`. Verify `git check-ignore ansible/inventory/credentials/x` succeeds, the example holds only `198.51.100.x` addresses and device names, and `gitleaks` reports no finding.
- [ ] 1.3 Create the gitignored `host_vars/bastion_01.yml` from the example with the real controller address and the first approved device list. Verify `git check-ignore` lists it and every `host` in `bastion_pathways` is an inventory host name or has an `address`.

## 2. Terraform Stack

- [ ] 2.1 Create `terraform/homelab/stacks/bastion/` from `stacks/ai-sandbox-03`: `main.tf` with one `module "guest"` on `modules/vm-cloudinit` and `profile = "small"`, `variables.tf`, `providers.tf`, `versions.tf` and `terraform.tfvars.example` with placeholders only. Verify the comments state the shape, the Profile reason and why the name is not `JumpBox`.
- [ ] 2.2 Create the gitignored `terraform.tfvars` with `node_name = "<second-node>"`, template `9003`, VM ID, name `bastion-01`, address, gateway, DNS servers and SSH keys. Run `terraform init -backend=false` and `terraform validate`. Verify both succeed and `git check-ignore` lists the file.
- [ ] 2.3 Run `terraform plan` (through the controller tunnel if the Mac cannot reach Proxmox). Verify it adds exactly one guest on the second node with 1 core, 2048 MB and 16 GB, and that `terraform plan` in two other Stacks shows no change.

## 3. Baseline extension

- [ ] 3.1 In `ansible/roles/baseline` let each `baseline_ufw_rules` item take `direction`, `interface`, `to_ip` and `insert`, add `baseline_ufw_default_outgoing` (default `allow`) and `baseline_ssh_interface` (default empty), and use them in the SSH rule and the default-policy task. Document the options in `docs/ansible.md`. Verify `ansible-playbook --syntax-check` passes and `defaults/main.yml` shows every new option with a default that keeps today's behavior.
- [ ] 3.2 Add the console password option to Baseline: `baseline_admin_password_managed` (default false), the `password` lookup under `{{ inventory_dir }}/credentials/`, a stable SHA-512 salt from the host name, `ansible.builtin.user` with `no_log`, and a note that `sshd-baseline.conf.j2` keeps password login off. Verify with a local test play that the lookup returns the same 32-character value on two runs, that the file mode is 0600, that the hash is identical on two runs, and that no value appears in the task output.
- [ ] 3.3 Run Baseline in `--check --diff` against two existing guests that did not opt in (for example `ai_sandbox_03` and one `dns` host) with `live_apply` as needed. Verify the run reports no changed task, so the new options changed nothing for them.

## 4. Bastion role

- [ ] 4.1 Create `ansible/roles/bastion/` with `defaults/main.yml` and the pathway resolution: each `bastion_pathways` item resolves to an address from `hostvars[host].ansible_host` or its `address`, and the role refuses an item that resolves to nothing, a resolver in the guest's DNS servers that is not in the list, and a missing `bastion_controller_address`. Verify with local test plays that each refusal names the item.
- [ ] 4.2 Add the sshd drop-in `/etc/ssh/sshd_config.d/60-bastion.conf` with `AllowTcpForwarding local`, `PermitOpen` rendered from the resolved list, `AllowAgentForwarding no`, `X11Forwarding no`, `PermitTunnel no`, `GatewayPorts no` and `AllowStreamLocalForwarding no`, validated with `sshd -t`. Verify the rendered file lists exactly the resolved `address:port` pairs and the validate step rejects a deliberately broken template.
- [ ] 4.3 Add the firewall tasks in the order of design decision 5: approved allows, private-range denies, public allows (TCP 443, UDP 41641, UDP 3478, UDP 123), and the removal of the ICMP echo-request input rule from `before.rules`. Add the bootstrap rule with comment `bastion-bootstrap` when `bastion_lockdown` is false and delete it when true. Verify `ufw show added` on a test guest lists the rules in that order, with the denies before the public allows.
- [ ] 4.4 Add the HTTPS switch for the package sources (`ubuntu.sources` URIs to `https://`) and enable `serial-getty@ttyS0`. Verify `apt update` succeeds with only TCP 443 open outbound, and `systemctl is-enabled serial-getty@ttyS0` returns `enabled`.
- [ ] 4.5 Add the lockdown guard: when `bastion_lockdown` is true the role asserts `tailscale status --json` reports `Running` before it touches the firewall, then sets the default outgoing policy to deny. Verify a run with `bastion_lockdown: true` on a guest that is not on the tailnet fails with a message that names the tailnet and leaves the firewall unchanged.
- [ ] 4.6 Add `"bastion": "bastion"` to `ROLE_GROUPS` in `ansible/inventory/generate.py` (not in `live_vms`), add the `tailscale` and `bastion` plays to `ansible/playbooks/site.yml` scoped to the `bastion` group, and add `docs/bastion.md` (inputs, create, configure, the two phases, `ssh -J` use, recovery through the Proxmox console, rollback). Verify `ansible-playbook --list-tasks` shows Baseline, Tailscale, bastion in that order and that Docker and the service plays do not target the group.

## 5. Export script

- [ ] 5.1 Add a "Guest console logins" section to `scripts/obsidian-export.py` that reads `ansible/inventory/credentials/<host>-administrator` for each guest in the inventory and writes guest, `administrator`, password and source path into `Current-Deployment.md`. Guests without a file are not listed. Update `docs/guides/Guide-Obsidian-Vault.md` with the `rsync` pull from the controller. Verify with `OBSIDIAN_DIR` set to a temporary directory: the section lists a guest that has a file, omits one that has none, the script still refuses a path inside the repository, and the output holds no value from `private.yml`.

## 6. Deploy and verify

- [ ] 6.1 Apply the `bastion` Stack and regenerate `hosts.yml`. Verify the guest runs on the second node, `ssh -i <role-key> administrator@<guest> true` works from the controller, and only the new host entry was added to the inventory.
- [ ] 6.2 Run `site.yml --limit bastion` twice in phase 1 with `baseline_admin_password_managed: true`. Verify the second run reports zero changed tasks, the password file exists at mode 0600 on the controller, SSH refuses the password, and the owner logs in at the Proxmox console of the guest as `administrator` with the generated password.
- [ ] 6.3 Join the guest to the main tailnet (by hand, or with `tailscale_auth_key`). Verify `tailscale ip -4` returns an address, tailnet SSH from the owner's device works, and LAN SSH from the controller still works through the bootstrap rule.
- [ ] 6.4 Put the controller on the tailnet (or choose a tailnet device to run Ansible from) and set `ansible_host` for the guest to its tailnet address in `host_vars/bastion_01.yml`. Verify `ansible -m ping bastion_01` works over the tailnet.
- [ ] 6.5 Set `bastion_lockdown: true` and run the playbook twice. Verify the second run changes nothing, LAN SSH to the guest is refused, an `nmap` scan from the LAN shows no open port, ICMP from the LAN gets no reply, and tailnet SSH still works.
- [ ] 6.6 Reboot the guest. Verify it rejoins the tailnet, tailnet SSH works, and `ufw status verbose` still shows default deny incoming and outgoing.
- [ ] 6.7 Test the pathways. Verify `ssh -J administrator@<jumpbox-tailnet-name> administrator@<approved device>` logs in with the client's own key, a jump to an unlisted LAN address and a jump to a listed address on an unlisted port are both refused, `find /home/administrator -name 'id_*'` finds nothing, and `apt update` succeeds.
- [ ] 6.8 Pull `ansible/inventory/credentials/` from the controller to the Mac and run the export. Verify `Deployed/Current-Deployment.md` in the vault lists `bastion-01`, `administrator` and the password, and the password logs in at the console.
- [ ] 6.9 Run `terraform plan` in every other Stack and `gitleaks` over the repository. Verify no Stack shows a change (other than any change that already existed before this one) and no real secret, address or ID appears in a committed file.

## 7. Documentation

- [ ] 7.1 Update `docs/ansible.md` (Role-to-playbook map and the Baseline options), `docs/service-catalog.md` (jumpbox row), `docs/proxmox-inventory.md` (`bastion` row), `docs/recovery-runbook.md` (rebuild order and the console-password recovery), `docs/security.md` (tailnet-only inbound, allow-list outbound, the 443 exit, the console password), `docs/guides/Guide-Security-and-Scanning.md` (`ssh -J`, `ufw` direction and interface rules), `docs/guides/Guide-Tailscale.md` (the jumpbox) and the `CONTEXT.md` glossary (add **Jumpbox**, and note it is the `bastion` Role, not the Controller). Add the Decision note `Decisions/Decision-Bastion-Jumpbox.md` in the vault with status and task count, link it from the vault index, and run the vault export. Verify none of the repository docs names a real VM ID, MAC or address and the vault notes hold no repository secret.

## Workflow follow-up

- Archive the change after the owner confirms the verification results, following `openspec/config.yaml` archive guidance (update the Decision note first).
- Archive `rakazo-ai-sandbox-03` first, or keep its `tailscale` role in the working tree, because this change depends on it.
