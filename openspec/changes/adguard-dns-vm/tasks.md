# Tasks

## 1. Capture and private inputs

- [x] 1.1 Confirm the layers this change reuses exist: `modules/vm-cloudinit`, a Golden image template on **both** nodes, the `dns_host` and `compose_services` roles, and a working `ansible/inventory/generate.py`. Verify by reading the module variables and by planning one existing cloud-init Stack.
- [ ] 1.2 Capture the old state before any change: read the custom DNS records and the upstream resolvers from the running Pi-hole pair, and record which resolver addresses the router advertises to clients. Verify the capture lists every custom record you expect.
- [ ] 1.3 Record the private Terraform inputs in the Stack's gitignored `terraform.tfvars`: for each guest its node name, a free VM ID from the private masterlist, the name (`dns-01`, `dns-02`), its node's template VM ID, the old pair's MAC address, the old pair's static IPv4 address, gateway, DNS servers and SSH keys. Verify `git status` shows only the `.example` file.
- [x] 1.4 Add the AdGuard inputs to the `dns` group's gitignored private variables: admin user, password, bcrypt hash of that password, pinned image tag, upstream resolvers from 1.2, and the `dns_custom_records` list seeded from 1.2. Update the committed `private.example.yml` to document the shape. Verify a local check that the bcrypt hash matches the password, and that committed files hold placeholders only.

## 2. Terraform Stack rebuild

- [x] 2.1 Rewrite `terraform/homelab/stacks/dns/` from `vm-legacy` to `vm-cloudinit`: a `for_each` over the two guests, `profile = "small"`, identity variables, and comments that state the micro shape and the cutover. Keep `terraform.tfvars.example` placeholders only. Verify `terraform validate` passes.
- [x] 2.2 Run `terraform init -backend=false` and `terraform validate` in the Stack. Verify both succeed.
- [x] 2.3 Run `terraform plan` with the real `terraform.tfvars`. Verify it destroys exactly the two imported Pi-hole guests, creates exactly the two micro guests on the declared nodes, and reports no change to any other Stack's guest.
- [x] 2.4 Run the apply at a quiet time; DNS is down while the new pair clones and boots. Verify both guests boot on their nodes, cloud-init creates `administrator` with the old static addresses, the guest agent answers, and SSH with the Role key works on both.
- [x] 2.5 Verify the takeover: a LAN client that queries the two resolver addresses receives DNS answers again, and the MACs match the old pair.

## 3. Inventory and playbook wiring

- [x] 3.1 Update the private `inventory/addresses.yml` entries for the new guest names and regenerate `hosts.yml`. Verify the `dns` group contains `dns_01` and `dns_02` with the right addresses, nodes and VM IDs.
- [x] 3.2 Add an `adguard_dns` play for the `dns` hosts to `site.yml`, after `compose_services`. Verify the play order is Baseline → `dns_host` → `compose_services` → `adguard_dns`.
- [x] 3.3 Verify the group connection: `ssh -i <dns-key> administrator@<guest>` succeeds on both guests.

## 4. AdGuard service and records role

- [x] 4.1 Rewrite `ansible/roles/compose_services/templates/projects/routing_dns.yml.j2`: replace the Pi-hole service with `adguard/adguardhome:{{ tag }}`, the `./adguard/confdir` volume, published 53/tcp and 53/udp, and the admin page on the container's port 80 behind the unchanged Traefik. Verify `docker compose config` parses on a guest and no `PIHOLE` variable remains.
- [x] 4.2 Create `ansible/roles/adguard_dns/`: defaults for the domain, the API base and the image tag; a seed task that templates `AdGuardHome.yaml` with `force: false` (listen ports, admin user with the bcrypt hash, upstream resolvers), asserts the hash matches the password, and restarts the container once when the seed lands; reconcile tasks that list, add and delete rewrites through the AdGuard API with basic auth. Verify `ansible-playbook --syntax-check` passes.
- [x] 4.3 Run the playbook from the controller against the `dns` group. Verify both guests run AdGuard Home and Traefik, port 53 answers on both, the admin page through the reverse proxy asks for a login, and a domain on the default block lists is blocked.
- [x] 4.4 Verify the seeded records: query a LAN name and its `.ts.` name on both resolvers and confirm both answer the expected addresses.
- [x] 4.5 Change test: add a throwaway record to the file, run the playbook, and verify both resolvers answer it; remove it, run again, and verify neither answers. Confirm no container restarted during either run.
- [ ] 4.6 Idempotency: re-run the playbook with an unchanged file and verify no changed tasks; reboot both guests and verify the containers return and 53 answers again.
- [x] 4.7 Drift test: add a rewrite in the admin page that is not in the file, run the playbook, and verify the role removes it on both guests.

## 5. Cutover and cleanup

- [x] 5.1 Verify the old pair is gone: Proxmox lists no guest of the old DNS pair, and the `dns` Stack plans clean with only the two micro guests.
- [x] 5.2 Remove the Pi-hole inputs from the private variables and the compose environment. Verify a repository search finds `pihole` only in migration notes and history.
- [x] 5.3 Keep the old Pi-hole VM and data backups on the NAS until the new pair has served the LAN cleanly. Verify the backups are still listed on the NAS before any cleanup of them.

## 6. Vault export and rules

- [x] 6.1 Extend `scripts/obsidian-export.py` to read the `dns_custom_records` list and write `Deployed/DNS-Records.md` as a private generated note with the same guards. Verify the script still refuses a target inside the repository and refuses to write when Proxmox is unreachable.
- [x] 6.2 Add the note to the private-notes rules text in `README.md`, `openspec/config.yaml`, `docs/guides/Guide-Obsidian-Vault.md` and the vault's `00-Index.md` and `Security-and-Secrets` note. Verify a vault search finds live addresses only in the generated private notes.
- [x] 6.3 Run the vault export on the home network. Verify `DNS-Records.md` matches the records file and `VM-List.md` shows the new pair.

## 7. Checks and documentation

- [ ] 7.1 Run `gitleaks` over the changed committed files and `openspec validate adguard-dns-vm`. Verify both are clean, and verify the other Stacks still plan without new changes.
- [x] 7.2 Documentation: update `docs/ansible.md` (dns row: `dns_host` and `adguard_dns`, AdGuard project), `docs/proxmox-inventory.md` (dns rows: micro cloud-init pair), `docs/recovery-runbook.md` (dns restore: `confdir`, the records file, Traefik files), `docs/service-catalog.md` (AdGuard Home row), add the runbook `docs/adguard-dns.md`, add `docs/guides/Guide-AdGuard-Home.md`, and update the `Guide-Home-Services` and `Guide-Start-Here` rows. Verify a search over the repository and the vault hand-written notes leaves no stale `Pi-hole` claim, and confirm the export copies the new guide into the vault.

## 8. DNS masterlist file

- [x] 8.1 Create `ansible/inventory/group_vars/dns/records.yml` (gitignored) holding `dns_custom_records` (deployed) and `dns_planned_records` (planned or stopped), each entry with `host`, `target`, `lan_ip` and an optional `ts_ip`; add the committed `records.example.yml` and its `.gitignore` rule; move `dns_custom_records` out of `private.yml`. Verify committed files hold placeholders only and `ansible-playbook --syntax-check playbooks/site.yml` passes.
- [x] 8.2 Point `ansible/roles/adguard_dns` and `scripts/obsidian-export.py` at `records.yml` for the deployed list. Verify a `--check --diff` run against the `dns` group reads the new file, and that the export still refuses a target inside the repository.
- [x] 8.3 Populate the deployed list from the vault's `VM-List` and `DNS-Records` notes: the two Proxmox nodes, the resolver pair (plain and Traefik-label names), the controller, the bastion, the `Rocinante` host with its `jellyfin`, `books`, `immich`, `grafana` and `contmetrics` service names, the DSH guest with `dsh` and `keycloak.dsh`, the Rakazo guest, the model gateway, `meridian`, `nas`, `pbs-01` and `k3s-control-01`; populate the planned list with the stopped and not-yet-live names (`ai-sandbox-02`/`hermes`, `barkeith`, the games guest and its two game names, `edwardisrael`, the jumpbox, the k3s workers, the five Containarr names, the firewall appliance, `w11`). Verify the row counts match the vault notes and no live address lands in a committed file.

## 9. Client-aware answers on both resolvers

- [x] 9.1 Extend the `adguard_dns` reconcile: dual-network entries get client-scoped `$dnsrewrite` rules between `# BEGIN ANSIBLE MANAGED DNS` / `# END ANSIBLE MANAGED DNS` markers in `/control/filtering/set_rules` (LAN ranges answer the LAN address, `100.64.0.0/10` answers the Tailscale address) with their `.ts.` name in `/control/rewrite`; LAN-only entries keep the shared name in `/control/rewrite`; the reconcile deletes any global rewrite that would shadow a dual-network shared name. Verify with a throwaway record on both resolvers that a LAN-side query answers the LAN address and a tailnet query answers the Tailscale address.
- [x] 9.2 Verify source-IP visibility before anything depends on it: the AdGuard query log on both resolvers shows the LAN client's own address for LAN queries and a `100.64.0.0/10` address for tailnet queries. If the log shows the Docker bridge gateway instead, stop and switch the `adguardhome` service to host networking before continuing.
- [x] 9.3 Re-verify idempotency and drift under the new logic: an unchanged masterlist run reports no changed tasks and restarts no container; a rewrite or managed-rule edit made only in the admin page for a managed name is removed on both guests; a manual ad-block rule outside the markers survives. Verify with a second run and a deliberate UI change.

## 10. Deployment access through the on-demand tailnet container

- [ ] 10.1 Record the remote-deploy path in the `docs/adguard-dns.md` runbook: at home, SSH to the controller over the LAN; away, start the on-demand Tailscale container (`tailscale-b-ondemand`, ephemeral node `infra-agent-ondemand`, SOCKS5 on loopback port 1055) with a single-use, one-hour auth key minted from the Tailscale OAuth client (ID and secret named by their operator-profile `.env` variables `TS_PVE_ACCESS_CLIENTID` and `TS_PVE_ACCESS_CLIENTSECRET`, values never committed), SSH to the controller's tailnet address through the proxy, run the playbook from the controller, then stop the container. Verify the documented command sequence runs exactly as written.
- [ ] 10.2 Prove the path before relying on it: from off the home LAN, start the container, mint the key, and SSH to the controller's tailnet address through the loopback SOCKS proxy. Verify `hostname` answers on the controller through the proxy, a read-only `--check --diff` play runs from there, and the ephemeral node is gone from the tailnet after the container stops.

## 11. Resolvers and Rocinante on the tailnet

- [x] 11.0 Settle which tailnet the resolvers belong to (the controller, bastion and ai-sandbox guests are in one tailnet; a key minted from the operator's admin API token joined `dns_01` and `dns_02` to another). Either re-join the resolvers to the guests' tailnet with a key minted for it, or move the guests. Verify `MagicDNSSuffix` from `tailscale status --json` is identical on the resolvers, the controller and every guest whose Tailscale address the masterlist names.
- [x] 11.1 Extend the `tailscale` play in `playbooks/site.yml` to the `dns` hosts and the `coreservices` host with `tailscale_accept_dns: false` (the `dns` guests are Live VMs: check mode first, then `-e live_apply=true`). Verify both DNS guests appear in `tailscale status` with a `100.64.0.0/10` address and that `/etc/resolv.conf` on each still points upstream, not at MagicDNS.
- [x] 11.2 Re-join `Rocinante-MediaServices` to replace its stale tailnet entry (see the vault's `Known-Issues`): run the role, and if the stored key is rejected, join once from the Proxmox console and converge with the role. Verify the guest shows online in `tailscale status` and its Tailscale address lands in the masterlist's `rocinante` row and its service rows.
- [ ] 11.3 Split DNS (manual, Tailscale admin console): point the internal domain at the two resolvers' Tailscale addresses. Verify from a device off the home LAN (or a tailnet-only client) that `dig <host>.<domain>` answers without reaching any LAN DNS server.
- [ ] 11.4 Open the tailnet range on published service ports: allow `100.64.0.0/10` on the DSH SSO and Keycloak ports in the `ai_sandbox` group vars; confirm the `dns` group's 53/80/443 rules need no source change. Verify the SSO and Keycloak pages answer over the tailnet and that SSH on the `ai_sandbox` guests still refuses tailnet clients.

## 12. End-to-end Pattern 1 verification

- [x] 12.1 At home on the LAN: every deployed shared name answers its LAN address and the services open as before (`rocinante` and its five service names, `dsh`, `rakazo`, `nas`, `pbs-01`). Verify with `dig` against both resolvers plus one browser check per Traefik-fronted name.
- [ ] 12.2 Away from home over the tailnet: dual-network names answer their Tailscale addresses (`rocinante`, `jellyfin`, `books`, `immich`, `grafana`, `dsh`, `keycloak.dsh`, `rakazo`, the model gateway, the controller, the bastion); LAN-only names still answer their LAN address (`nas`, `pbs-01`, `meridian`, `k3s-control-01`). Verify by query and by opening one service per group.
- [ ] 12.3 Names that must not answer: no planned name resolves on either resolver (NXDOMAIN or no answer), and every `.ts.` name still answers its Tailscale address from both networks. Verify with a query list covering one planned name per group and every `.ts.` name.
- [ ] 12.4 Tailscale left connected at home (before the On-Demand automation is set): confirm the shared names still answer — with Tailscale addresses — and one service opens through the tailnet. Verify once from the home LAN with Tailscale connected, and record the behavior in the AdGuard guide.
- [ ] 12.5 Names through the on-demand proxy: with Split DNS live (11.3), resolve the controller by its shared name through the on-demand container's `socks5h` proxy. Verify `ssh <controller>.<domain>` answers off-LAN with no raw address in the command.

## 13. Vault export and documentation

- [ ] 13.1 Extend `scripts/obsidian-export.py` to write `Deployed/DNS-Records.md` with a Deployed table and a Planned table, both from `records.yml`, keeping the in-repo and offline guards. Verify on the home network, after a masterlist change, that both tables match the file.
- [ ] 13.2 Documentation: update `docs/adguard-dns.md` (the masterlist workflow, caller-aware answers, promoting a planned record, and the remote-deploy path through the on-demand container), `docs/ansible.md` (dns row and the new `records.yml`), `docs/network-architecture.md` (tailnet Split DNS and caller-aware answers), `docs/guides/Guide-AdGuard-Home.md` (the rule logic, the markers, the On-Demand home-Wi-Fi step), `docs/guides/Guide-Model-Gateway-and-Tailscale.md` (Split DNS pointing at the resolvers, and the on-demand container as the deploy path to the controller), the `Guide-Home-Services` rows, and the vault's hand-written `Network-and-Access.md` and `Known-Issues.md` (drop the stale Rocinante tailnet entry once re-joined). Verify a search over the repository and the hand-written vault notes leaves no stale claim about the two-name-only decision or the stale tailnet entry, and confirm the export copies the updated guides into the vault.
- [ ] 13.3 Refresh the vault's architecture diagram once the deployment is complete: update `Architecture/build_drawio.py` (a tailscale container on `DNS-01`, `DNS-02` and `Rocinante-MediaServices`; the Split DNS flow from the tailnet to the two resolvers; the caller-aware answer note next to the DNS flows; the on-demand container's box noting the deploy path to the controller), regenerate `Homelab-Infrastructure.drawio` and export `Homelab-Infrastructure.png`, and update the `Architecture/Homelab-Diagram.md` note (live snapshot date, the new flows). Verify the exported PNG renders, and that the page still holds no addresses, VM IDs or secrets.
