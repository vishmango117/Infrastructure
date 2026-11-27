# Tasks

## 1. Preparation (before importing the protected guests)

- [x] 1.1 Confirm the firewall guest holds no configuration worth exporting (owner: installed but never configured); its replacement is built in group 11
- [x] 1.2 Take a manual `vzdump` of each protected Live VM (coreservices and both dns); verify each backup is listed on the backup storage and its config can be read back
- [x] 1.3 Refresh the private Masterlist from a read-only API pull and record the two guests added since the last pull; verify the Masterlist lists every guest the API reports

## 2. Repository layout and tooling

- [x] 2.1 Create `terraform/homelab/` with `modules/` and `stacks/`, a pinned provider constraint, and `.example` variable files; verify `terraform init` and `terraform validate` pass in an empty Stack
- [x] 2.2 Confirm `.gitignore` covers `*.tfstate`, `*.tfvars` and `docs/private/`; verify `git status` shows none of them after creating dummy files
- [x] 2.3 Run the repo's secret scan over the new files; verify it reports no findings

## 3. Module shapes (homelab/vm-modules)

- [x] 3.1 Build `vm-legacy` with Profile support and override variables for CPU type, agent, start-on-boot, balloon, MAC, disk I/O thread and NIC firewall flag; verify `terraform validate` passes and a plan for a sample guest shows the expected attributes
- [x] 3.2 Build `vm-cloudinit` (clone, admin user, static address, gateway, tags); verify validate passes and a sample plan clones the expected template
- [x] 3.3 Build `vm-appliance` (explicit disk bus, NIC model, optional installer attach); verify validate passes
- [x] 3.4 Define the Profiles (`small`, `medium`, `large`, `memory-heavy`) in one place; verify each Profile resolves to its stated cores, memory and disk
- [x] 3.5 Document the three shapes and how to choose one in `docs/`; verify the documented example plan runs as written

## 4. Golden image templates (homelab/golden-image)

- [x] 4.1 Create the template Stack that builds a template on the node that has none; verify a plan shows only the new template
- [x] 4.2 Apply the template Stack; verify the new template exists, has the guest agent enabled and a normal console, has no unused disks, and that a clone boots on the network
- [x] 4.3 Record the image source and version in `docs/`; verify the doc names the exact file, version and staging steps

## 5. Tracer-bullet import: gameservices (homelab/live-vm-import)

- [x] 5.1 Write the gameservices Stack using `vm-legacy` with values from the gitignored variable file; verify `terraform validate` passes
- [x] 5.2 Import a throwaway copy of the gameservices guest first, then the live guest; verify `terraform plan` reports no changes for both
- [x] 5.3 Record in the Stack that the guest does not start on boot and stays stopped; verify the plan still reports no changes
- [ ] 5.4 Write the import procedure (copy first, then live) and the drift-fix rules in `docs/`; verify a second reader can follow it to a zero-change plan

## 6. Remaining Live VM imports (homelab/live-vm-import)

- [x] 6.1 Import the coreservices Stack against a copy first, then the live guest; verify `terraform plan` reports no changes for both
- [x] 6.2 Import the dns Stack (both VMs, using whichever shape each has) against copies first, then the live guests; verify the plans report no changes
- [x] 6.3 Import the controller Stack; verify the plan reports no changes
- [x] 6.4 Import the data-platform and dev-sandbox Stacks; verify each plan reports no changes
- [x] 6.5 Import the remote-access and finance Stacks as found (installer media may still be attached); verify each plan reports no changes and neither guest is modified
- [x] 6.6 Compare the live guest list with the Stacks; verify every guest except the NAS is declared exactly once (the two hand-built templates were deleted, so none are left undeclared)
- [x] 6.7 Import the new `aisandbox01` guest (VM 108) as the `ai-sandbox` Stack; verify the plan reports no changes
- [x] 6.8 Classify every Role as core or auxiliary and emit `vm_category` in the generated inventory; verify each host carries the expected value
- [x] 6.9 Keep the stopped guests off: set `started = false` and `on_boot = false` for dev-sandbox, the old firewall and both k3s workers; verify each plan reports no unexpected change

## 7. Appliance and desktop shapes

- [x] 7.1 Import the firewall Stack using `vm-appliance`; verify the plan reports no changes
- [x] 7.2 Import the windows-desktop Stack as found; verify the plan reports no changes and it stays stopped
- [x] 7.3 Document, per guest, which steps Terraform covers and which are manual; verify the table lists every appliance and desktop guest

## 8. k3s-main (homelab/k3s-main)

- [x] 8.1 Write the k3s-main Stack (one control plane, two workers on three distinct nodes); verify validate passes and the plan shows three nodes on three hosts
- [x] 8.2 Archive the previous k3s state outside the repository; verify the archive file exists
- [x] 8.3 Create the three new nodes alongside the old ones and, after owner confirmation, remove the old nodes; verify three nodes are running and report their addresses
- [x] 8.4 Verify the three new nodes are reachable with the admin user, with the expected hostname, address and gateway, using read-only SSH checks

## 9. Ansible configuration (homelab/vm-configuration)

- [x] 9.1 Create the Ansible layout (`ansible.cfg`, an inventory generator that writes a gitignored `hosts.yml` from the Stacks, committed `.example` files); verify the generated file lists a group per Role and `git status` does not show it
- [x] 9.2 Write the `baseline` role (updates, packages, admin user and keys, key-only SSH, host firewall, fail2ban); verify on the blank k3s nodes that the first run applies and a second run reports zero changed tasks
- [x] 9.3 Write the `docker` role; verify on a disposable VM built from the Golden image that Docker and Compose install, the admin user can use them, and a second run changes nothing
- [x] 9.4 Write the `k3s_server` and `k3s_agent` roles with the join token from a gitignored variable; verify all three k3s nodes report ready with a read-only `kubectl` check
- [x] 9.5 Write the `media_mounts` role; verify on a disposable VM against a stand-in SMB server that a share mounts, is readable, and a second run changes nothing
- [x] 9.6 Write the `compose_services` role and add each Role's compose projects from the private snapshot; verify every template validates with `docker compose config` and matches the snapshot's images, ports and containers apart from documented differences
- [x] 9.7 Write the dns role definition (what the dns guests run today); verify on a disposable VM that the resolver releases port 53, the host still resolves names, and the resolver answers
- [x] 9.8 Write the RustDesk project and the finance host settings; verify on a disposable VM that the RustDesk server runs on its ports behind the firewall rules and a second run changes nothing
- [x] 9.9 Write the site playbook mapping every Standard VM Role to its roles; verify `ansible-playbook --syntax-check` passes and `--list-hosts` shows the expected guests per Role
- [x] 9.10 Document the Ansible layers, order and live-system rules in `docs/`; verify the documented check-mode command runs as written on a disposable VM
- [x] 9.11 Run the repository's secret scan over the Ansible files; verify it reports no findings
- [ ] 9.12 Create the `administrator` user on every Standard VM except the NAS (`baseline.yml --tags admin`); verify key login works and password login is refused — controller done 2026-11-09; remaining hosts blocked on sudo/SSH access

## 10. Recovery order and close-out (homelab/recovery-order)

- [x] 10.1 Write the recovery runbook in dependency order (nodes, templates, NAS as external prerequisite, firewall and dns, controller, others), with each step naming its Stack, its playbook and manual steps; verify every Role in the inventory appears
- [x] 10.2 Record the current limits (no resilient backups) and the deferred phases with reasons; verify the doc lists all the deferred phases
- [x] 10.3 Update `docs/proxmox-inventory.md` so every Role except the NAS is shown as managed; verify no Role is marked unmanaged by mistake
- [x] 10.4 Refresh the private Masterlist from a final API pull; verify it matches the Stacks
- [ ] 10.5 Rotate the Proxmox API token: create the new token, update the gitignored variables, delete the old one; verify a plan works with the new token and the old one is rejected — **deferred by the owner until the estate is stable**
- [x] 10.6 Dry-run the runbook on paper against the full Role list; verify there are no circular dependencies

## 11. Firewall rebuilt from scratch (homelab/vm-configuration, homelab/recovery-order)

- [x] 11.1 Extend the `vm-appliance` module to take extra network devices, each with an optional disconnected flag; verify the existing firewall Stack still plans no changes and a sample plan shows a disconnected second device
- [x] 11.2 Write the `opnsense` Stack (new guest, WAN on the existing bridge, LAN disconnected, installer attached) and apply it; verify the guest exists, the old firewall guest is untouched and the LAN device reports link down
- [ ] 11.3 Owner: run the installer from the Proxmox console, set the WAN address, create an API key; verify the web page answers from the owner's machine and the key works against the API
- [ ] 11.4 Write the `opnsense` Ansible role (interfaces, services, rules, anti-lockout) using the API; verify check mode, a real run, and a second run that changes nothing
- [ ] 11.5 Document the firewall rebuild and the open gateway-placement decision in `docs/`; verify the recovery runbook lists the Stack, the playbook and the manual steps
- [ ] 11.6 After owner confirmation, remove the old unconfigured firewall guest and its Stack state; verify the guest list and the plans still match

> Deferred 2026-11-08 by the owner: no firewall for now. Tasks 11.3–11.6 move to a new security-hardening change; the existing `opnsense` Stack and role stay unused until then.

## Workflow follow-up

- Archive the change once every task is done and the owner has reviewed the runbook.
- Still to do against the Live VMs: check-mode runs of the roles, one VM at a time. A copy of a Live VM cannot safely be booted on the LAN (same address and identity), so the roles were proven on a disposable VM instead. The Live VMs are blocked by sudo passwords, two changed SSH host keys and an unknown finance login (see `docs/ansible.md`).
- Still to do: the admin-user rollout (9.12) needs SSH and sudo access; the firewall build (group 11) is deferred to a new security-hardening change; Proxmox token rotation (10.5) is deferred until the estate is stable; Cloudflare token rotation remains.
