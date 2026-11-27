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
