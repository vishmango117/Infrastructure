# Design

## Context

See `proposal.md - Why`. What the repository already provides, read from the working tree:

- `stacks/cs-test` and `stacks/ai-sandbox-02` show the cloud-init Stack shape: one `module "guest"` on `modules/vm-cloudinit`, a `profile` (`small` is 1 core, 2048 MB, 16 GB), identity in a gitignored `terraform.tfvars`. Stacks that run on the second node use Golden image template `9003`; Stacks on `pve` use `9002`.
- `baseline` applies packages, key-only SSH (`sshd-baseline.conf.j2`), `ufw` with default deny incoming and **default allow outgoing (hard-coded)**, and fail2ban. Extra rules come from `baseline_ufw_rules`, each `{port, proto, rule, from_ip, comment}`. The SSH rule is `limit` from `baseline_ssh_from`. `community.general.ufw` matches an existing rule by port and comment, so a later change of source does not replace the old rule.
- `remote-access` already contains a guest named `JumpBox` (VM 106, RustDesk, stopped, Live). `CONTEXT.md` lists "jump box" as a term to avoid for the Controller. The wayfinder notes already reserve the Role name `bastion`.
- `scripts/obsidian-export.py` writes the private vault notes `Deployed/VM-List.md` and `Deployed/Current-Deployment.md` (guests, SSH commands, logins and tokens). It runs on the machine that has the vault (the Mac), reads gitignored sources (`private.yml`, `connection.yml`, files on guests over SSH), refuses a target inside the repository and refuses to write when Proxmox is unreachable. `Current-Deployment.md` is the Masterlist note that holds credentials.
- The `tailscale` role from the in-flight change `rakazo-ai-sandbox-03` installs Tailscale, joins from `tailscale_auth_key` or skips when the guest is already joined, and never uses Funnel.
- OPNsense is not in the traffic path (`opnsense_in_path: false`), so a network firewall cannot enforce this today.
- The controller is not on a tailnet. The owner has two tailnets: the main one (devices and most guests) and the Proxmox tailnet (reaches the second Proxmox node).

## Goals / Non-Goals

**Goals:**
- One small guest on the second node that is reachable only over Tailscale and reaches only an approved LAN device list.
- A lockdown that is staged, repeatable and cannot silently cut the operator off.
- A generated console password for `administrator`, stable, never committed, recorded in the vault Masterlist.
- The jumpbox stores no key, so its compromise does not hand over the estate.

**Non-Goals:**
- Network-level (OPNsense) rules, session recording, MFA, certificate SSH, Tailscale SSH.
- Restricting target guests to accept SSH from the jumpbox only.
- Enabling the console password on existing Live VMs.

## Decisions

**1. Role `bastion`, guest `bastion-01`, on the second node, `small` Profile.**
The name `JumpBox` is taken by the RustDesk guest, and the glossary avoids "jump box" for the Controller. The owner's term stays in prose; the Role, Stack, group and host are `bastion`. the second node is the owner's explicit choice. A jumpbox runs `sshd` and `tailscaled` only, so 1 core and 2048 MB is enough. Alternative: `medium`. Rejected: nothing on the guest needs it.

**2. Host-level `ufw`, not OPNsense.**
OPNsense is not in the path, so a rule there would not see the traffic. The jumpbox enforces its own policy. Alternative: wait for the in-path firewall. Rejected: it blocks this change on an unscheduled network design. When OPNsense is in the path, the same approved list can become an alias.

**3. Extend Baseline with defaulted options; do not fork it.**
Four additions, all off by default so every existing guest renders the same rules: rule items accept `direction`, `interface`, `to_ip` and `insert`; `baseline_ufw_default_outgoing` (default `allow`); `baseline_ssh_interface` (default empty); and the console password option (decision 9). Alternative: a separate firewall in the `bastion` role. Rejected: it would fight Baseline's `ufw` ownership and run `ufw` twice.

**4. Inbound: SSH on `tailscale0` from the tailnet range only.**
Baseline's SSH rule is scoped with `baseline_ssh_from: 100.64.0.0/10` and `baseline_ssh_interface: tailscale0`. Default deny incoming covers everything else. ICMP echo is removed from `before.rules` so the LAN gets no reply either. Alternative: source-only scoping. Rejected: a source address does not prove the interface.

**5. Outbound: default deny, approved list first, private ranges denied, public ports last.**
Rule order in `ufw` is the policy. The `bastion` role writes it in this order:
1. Allow out to each approved device on its ports (from `bastion_pathways`).
2. Deny out to `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` and `169.254.0.0/16`, on every port.
3. Allow out to any on TCP 443, UDP 41641, UDP 3478 and UDP 123.
Step 2 sits before step 3 so that port 443 cannot reach an unlisted LAN device. Replies to inbound SSH pass through `ufw`'s established-connection rule, so no tailnet outbound rule is needed. Alternative: allow all outbound to public addresses. Rejected: the owner asked for an approved list; the four public ports are the minimum that Tailscale, time and HTTPS apt need. Port 443 to any public host is still a wide exit; see Risks.

**6. The approved list is names and ports; addresses come from inventory.**
`bastion_pathways` in the gitignored `host_vars/bastion_01.yml` is a list of `{host, ports, proto, comment}`. `host` is an inventory host name, and the address is `hostvars[host].ansible_host`. A device that is not in the inventory (a Proxmox node, the router) gives an `address` instead, still in the gitignored file. The committed example holds placeholder names and `198.51.100.x` addresses. The DNS resolvers set in cloud-init must appear in the list on port 53; the role refuses the lockdown if one is missing, because name resolution would break `tailscale` and `apt`. Alternative: a committed list of addresses. Rejected: the repository holds no real address.

**7. Forwarding is limited with `PermitOpen`, from the same list.**
A second sshd drop-in, `60-bastion.conf`, sets `AllowTcpForwarding local`, `PermitOpen <address:port> ...` rendered from `bastion_pathways`, `AllowAgentForwarding no`, `X11Forwarding no`, `PermitTunnel no`, `GatewayPorts no`, and `AllowStreamLocalForwarding no`. It is validated with `sshd -t`. Clients reach a target with `ssh -J administrator@<jumpbox-tailnet-name> administrator@<target>` using their own key, so the jumpbox holds no key. Alternative: agent forwarding. Rejected: it exposes the client's agent to the jumpbox. Alternative: keys stored on the jumpbox. Rejected: one stolen box would open every guest.

**8. Staged lockdown with its own bootstrap rule.**
The first Ansible run reaches the guest over the LAN from the controller. After the lockdown the LAN is closed, so the order matters:
1. Phase 1 (`bastion_lockdown: false`, the default): Baseline scopes SSH to the tailnet, and the `bastion` role adds a bootstrap rule `allow in 22/tcp from <controller address>` with the comment `bastion-bootstrap`. Tailscale joins (by hand or `tailscale_auth_key`).
2. The owner tests SSH over the tailnet address.
3. Phase 2 (`bastion_lockdown: true`): the role asserts the tailnet `BackendState` is `Running`, then deletes the bootstrap rule, applies the outbound policy of decision 5 and turns the default outgoing policy to deny. The inventory `ansible_host` then points at the tailnet address (a gitignored host variable), and the controller must reach that address.
The bootstrap rule has its own comment because Baseline matches rules by port and comment and would never replace it. The outbound policy is applied only in phase 2, so phase 1 keeps working downloads. Alternative: lock down in one run. Rejected: a typo in the tailnet join leaves a guest nobody can reach except through the Proxmox console. The console password (decision 9) is the recovery path for that case.

**9. The console password: Ansible `password` lookup, stable hash, opt-in.**
`baseline_admin_password_managed: false` by default. When true, Baseline reads `lookup('ansible.builtin.password', '<inventory_dir>/credentials/<host>-administrator length=32 chars=ascii_letters,digits')`. The lookup creates the file on first use (mode 0600 on the controller) and returns the same value afterwards. Baseline sets `ansible.builtin.user` `password` to `password_hash('sha512', <stable salt>)`, where the salt is the first 16 characters of the SHA-256 of the host name, so a rerun produces the same hash and reports no change. The task uses `no_log`. SSH password login stays off in `sshd-baseline.conf.j2`; this password serves the Proxmox console only. The files live under `ansible/inventory/credentials/`, added to `.gitignore`. Rotation is "delete the file and run again". Alternative: `openssl rand` in a shell task. Rejected: it needs custom idempotency, and the lookup already provides it. Alternative: Ansible Vault. Rejected: the repository does not use Vault, and the export script needs plain values.

**10. The export script is the path into the vault Masterlist.**
Ansible runs on the controller; the vault is on the Mac. The script gains one section, "Guest console logins", in `Current-Deployment.md`: for each `credentials/<host>-administrator` file present, it writes the guest name, `administrator`, the password and the source path. The owner pulls the directory from the controller first (`rsync -a <controller>:<repo>/ansible/inventory/credentials/ ansible/inventory/credentials/`). Guests without a file are not listed. The script keeps its checks: no write inside the repository, no write when Proxmox is unreachable. Alternative: Ansible writes into the vault directly. Rejected: the controller cannot reach the Mac's Google Drive, and it would bypass the export checks.

**11. Reuse the `tailscale` role; the jumpbox joins the main tailnet.**
`tailscale_serve_target` stays empty, so nothing is published. `tailscale_accept_dns` stays false because the guest resolves through its approved resolvers. The jumpbox joins the main tailnet, where the owner's devices are. Alternative: the Proxmox tailnet. Rejected as the default: that tailnet reaches only the Proxmox node. The owner can still change the tailnet by joining another one by hand.

**12. Verification is the definition of done.**
Build the guest (nothing to lose), run the playbook twice in phase 1, test tailnet SSH, flip to phase 2, run twice again, then prove: LAN SSH refused; tailnet SSH works; an approved device is reachable through `ssh -J`; an unlisted device and port are refused; the guest rejoins after a reboot; `apt update` works over HTTPS; no private key is on the guest; the console password logs in at the Proxmox console and SSH refuses it; the vault note lists it.

## Risks / Trade-offs

- **[Lockout after lockdown]** → Two phases, a `Running` assertion, a separate bootstrap rule, and the Proxmox console password as the recovery path. Task 6.2 tests the console login before lockdown.
- **[Console may not accept a login]** → `vm-cloudinit` uses a serial console (`vga: serial0`). The Proxmox console works only if `serial-getty@ttyS0` runs on the guest. Task 4.4 enables it in the role and checks it.
- **[Tailscale outage makes the jumpbox unreachable]** → Accepted. The Proxmox console is the fallback. The controller reaches other guests directly, not through the jumpbox.
- **[Controller has no tailnet path]** → After lockdown, Ansible needs the tailnet address. The owner joins the controller to the tailnet, or runs Ansible from a tailnet device. This is a task prerequisite, not code.
- **[TCP 443 to any public host is a wide exit]** → A compromised jumpbox could send data out over 443. The four public ports are the minimum Tailscale, time and HTTPS apt need. A tighter list needs per-address rules that change with Tailscale and Ubuntu, so it is not attempted. Private ranges stay closed, which protects the LAN.
- **[A resolver outside the list]** → The role refuses lockdown and names it. Changing the guest's `dns_servers` later needs a list update first.
- **[Plain console password on the controller and in the vault]** → Same exposure as the other Masterlist secrets. Files are mode 0600, ignored by git and never printed (`no_log`). The vault note is private and the script refuses to write into the repository.
- **[Baseline change affects every guest]** → Every option defaults to the current behavior. Task 3.3 runs Baseline in check mode against existing guests and expects no change.
- **[ICMP rule edit in `before.rules`]** → Remove only the input echo-request rule. Keep the "destination unreachable" rules that path MTU needs.
- **[Name confusion with the old `JumpBox` guest]** → Documented in `docs/bastion.md` and the glossary.

## Migration Plan

1. Confirm prerequisites: `vm-cloudinit`, Golden image `9003` on the second node, `generate.py`, the `tailscale` role in the working tree, a controller address and a free LAN address.
2. Create `terraform/homelab/stacks/bastion/` from `ai-sandbox-03`; fill the gitignored `terraform.tfvars`. Plan: one guest added on the second node.
3. Apply, regenerate the inventory, run Baseline with the new options (console password on, SSH scoped to the tailnet).
4. Join Tailscale (by hand, or with an auth key), add the bootstrap rule, and test tailnet SSH and `ssh -J`.
5. Join the controller to the tailnet, set `bastion_lockdown: true`, point `ansible_host` at the tailnet address, and run twice.
6. Pull the credentials directory to the Mac and run the export; check the vault note.
7. Rollback: remove the guest from the tailnet in the admin console, archive nothing (the guest holds no data), and destroy only the `bastion` Stack. Delete its credentials file.

## Open Questions

- Which LAN address does the jumpbox get, and which devices form the first approved list? These are private inputs, not design decisions.
- Does the owner prefer to join the controller to the tailnet, or run Ansible from a tailnet device after lockdown? Either works; the tasks name both.
