# Design

## Context

See `proposal.md - Why`. The layers this change reuses:

- `terraform/homelab/stacks/dns/` declares the imported pair with `modules/vm-legacy` and the `small` Profile. `modules/vm-cloudinit` is the module for new guests: it clones the Golden image on the target node and injects the admin user, the static address and SSH keys. `modules/profiles` defines `small` as 1 core, 2048 MB, 16 GB.
- `ansible/roles/dns_host` releases port 53 on the DNS guests; `ansible/roles/compose_services` deploys the `routing_dns` project, whose template runs Pi-hole behind Traefik. Traefik's static config, dynamic config and `acme.json` are restored data, not templates.
- `ansible/inventory/generate.py` maps the `dns` Stack to the `dns` group and reads guest addresses from the gitignored `inventory/addresses.yml`. The group's gitignored private vars already exist; committed `.example` files document their shape.
- The old pair holds the only copy of the custom records and the upstream resolvers. `docs/recovery-runbook.md` records manual VM backups of both DNS guests on the NAS.
- `scripts/obsidian-export.py` writes the private generated notes `Deployed/VM-List.md` and `Deployed/Current-Deployment.md`. It refuses to write inside the repository and refuses to write anything when Proxmox is unreachable.

## Goals / Non-Goals

**Goals:**
- Two micro cloud-init guests, one per node, that a single Terraform apply creates from the Golden image.
- AdGuard Home as the only resolver service, behind the existing Traefik, answering on the addresses the LAN already uses.
- One gitignored records file that one playbook run applies to both resolvers, without a restart, and that wins over manual UI changes.
- A private vault note that always matches the records file.
- A cutover that keeps the LAN addresses and retires Pi-hole in one reviewed plan.

**Non-Goals:**
- Split-view DNS with one shared name; the owner chose two names per host (LAN and `.ts.`).
- Tailscale on the DNS guests, public exposure of the admin page, and migration of Pi-hole statistics or filter lists.
- Any change to `compose_services`, `dns_host`, the Terraform modules or the Profiles.

## Decisions

**1. Rebuild the `dns` Stack in place, not a new Stack.**
The Stack keeps its name, so `ROLE_GROUPS`, the `dns` group and the `connection.yml` key all stay. The plan destroys exactly the two imported guests and creates the two micro guests. Alternative: a new `dns-adguard` Stack plus an archived old one. Rejected: it adds a state directory, a group mapping and a connection key for the same Role, and it leaves two Stacks that claim one Role.

**2. Micro sizing is the `small` Profile.**
AdGuard Home is one small service; 1 core, 2048 MB and a 16 GB disk cover it and the Traefik it already runs. The repository rule prefers an existing Profile before explicit overrides. Alternative: explicit `cores`, `memory`, `disk_size`, as `ai-sandbox-02` did. Rejected here: no owner override exists and no Profile change is needed. A new `micro` Profile is also rejected: a single-use Profile adds shared maintenance for two guests.

**3. The new pair takes over the old LAN addresses and MACs.**
The router and the clients keep their resolver addresses, so the cutover needs no change outside the repository. Any DHCP reservation that matches the old MACs keeps matching. Alternative: new addresses plus a router change. Rejected: it moves a setting this repository does not own and breaks client continuity.

**4. AdGuard Home runs inside the existing `routing_dns` project.**
The `routing_dns.yml.j2` template swaps the Pi-hole service for an `adguard/adguardhome` service that publishes 53 and serves its admin page to Traefik on the container's port 80. The Traefik service, its certificate files and their restore path stay untouched. Alternative: a role-owned Compose file like `hermes_agent`. Rejected: it would duplicate the Traefik service definition and its restored data files.

**5. Seed the AdGuard configuration once, then manage rewrites through the API.**
AdGuard Home rewrites its own YAML file at runtime, so a forced template would erase filters, clients and UI settings made after the seed. This is the same seed-once lesson as the Hermes `config.yaml`. The `adguard_dns` role templates `AdGuardHome.yaml` with `force: false`: listen ports, the admin user with a bcrypt password hash, and the upstream resolvers. The first run then restarts the container once, so the seed takes effect before any record is applied. Record changes never touch the file again. Alternative: template the whole file every run. Rejected: it fights the container's own writes and hides real UI state from the operator.

**6. The records live in the `dns` group's private variables.**
The list `dns_custom_records` sits in the group's gitignored private vars, which Ansible loads without any include. Each entry carries `host`, `lan_ip` and an optional `ts_ip`. The role applies `<host>.<domain>` for the LAN and `<host>.ts.<domain>` for Tailscale. The committed `private.example.yml` documents the shape with placeholders. Alternative: a new gitignored file under `docs/private/`. Rejected: it needs a new ignore rule and a `vars_files` include, and Ansible would not load it as group data.

**7. Records reconcile through the AdGuard API, with the file as the winner.**
The role reads `/control/rewrite/list` on each guest with basic auth, compares the answer with the rendered records, and adds or removes only the differences through `/control/rewrite/add` and `/control/rewrite/delete`. No restart happens. A rewrite that someone added only in the admin page is removed at the next run, because the file is the source of truth. Alternative: manual edits in the admin page. Rejected: no file holds the record list then, and the two resolvers drift.

**8. Admin credentials: one password, one stored hash.**
The private vars hold the admin user, the password for API basic auth, and a bcrypt hash of the same password for the seed file. The role asserts that the hash matches the password when it renders the seed. Alternative: compute the hash on the controller at render time. Rejected: it adds a `passlib` dependency to the Ansible venv for one value that rarely changes.

**9. Cutover: capture first, then one apply, then verify.**
The tasks read the old custom records and the old upstream resolvers before the apply, and copy them into the records file and the seed inputs. The apply destroys the old pair and creates the new pair; DNS is down for the minutes the clone and boot take. The Pi-hole data backup stays on the NAS until the new pair has run cleanly. Alternative: create the new pair on spare addresses, then re-point the router, then destroy. Rejected: it touches the router, which this repository does not manage, for an outage the owner accepts.

**10. The vault copy rides the existing export.**
`scripts/obsidian-export.py` reads the records file and writes `Deployed/DNS-Records.md` as a third private generated note, next to `VM-List` and `Current-Deployment`. The script's existing guards (no writes inside the repository; no writes when Proxmox is unreachable) cover the new note. The rules text in `README.md`, `openspec/config.yaml`, `Guide-Obsidian-Vault` and the vault index gains the note's name.

## Risks / Trade-offs

- [DNS is down for the minutes of the cutover apply] → Run the apply at a quiet time. The old pair's VM backups stay on the NAS as the rollback path.
- [Rollback is a restore, not a plan revert] → The apply destroys the old pair, so recovery means restoring the Pi-hole guests from the NAS backups, per `docs/recovery-runbook.md`.
- [Two resolvers can drift between playbook runs] → The reconcile makes the file win on both guests at every run. UI-added rewrites are removed by design; the guide says so.
- [The first run briefly starts AdGuard Home in setup mode] → The seed and the one restart happen inside the same playbook run, seconds after the container starts. No manual wizard step is needed.
- [A wrong bcrypt hash locks out the admin page] → The role asserts the hash against the password before the seed, and a task verifies the login through the reverse proxy.

## Migration Plan

1. Capture the old custom records and the upstream resolvers from the running Pi-hole pair.
2. Fill the private inputs, rewrite the Stack, and review a plan that destroys two and creates two.
3. Apply, then run the playbook: seed, restart, reconcile, verify.
4. Confirm both resolvers answer, block, and serve the records; then regenerate the vault notes.
5. Rollback, if needed: restore the old pair from the NAS VM backups and re-import the Stack state.

## Open Questions

- Which upstream resolvers does the old Pi-hole forward to today? The apply task reads them from its configuration before the cutover; the seed copies them.
- Does the router advertise both resolver addresses to clients, or only one? A verification task answers this before the cutover; it does not change the design.
