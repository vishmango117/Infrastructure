# Design

## Context

See `proposal.md - Why`. The layers this change reuses:

- `terraform/homelab/stacks/dns/` declares the two micro guests with `modules/vm-cloudinit` and the `small` Profile (1 core, 2048 MB, 16 GB), cloned from the Golden image on each node. Applied; the old Pi-hole pair is destroyed.
- `ansible/roles/dns_host` releases port 53 on the DNS guests; `ansible/roles/compose_services` deploys the `routing_dns` project (AdGuard Home behind Traefik, port 53 published, admin page on the container's port 80, loopback port 3000 for the API); `ansible/roles/adguard_dns` seeds `AdGuardHome.yaml` once and reconciles rewrites through the API.
- `ansible/roles/tailscale` joins Ubuntu guests to the tailnet (used by `ai_sandbox_03` and `bastion_01`), with `tailscale_accept_dns` and `tailscale_join` switches and an auth key from the gitignored `group_vars/all/private.yml`.
- `ansible/inventory/generate.py` maps the `dns` Stack to the `dns` group. The group's gitignored private vars hold the AdGuard admin values; the records list moves to its own file (Decision 12).
- `scripts/obsidian-export.py` writes the private generated notes `Deployed/VM-List.md`, `Deployed/DNS-Records.md` and `Deployed/Current-Deployment.md`. It refuses to write inside the repository and refuses to write anything when Proxmox is unreachable.
- Ansible runs from the controller guest (`AzureDragon-Ansible`), which holds the per-Role keys and the gitignored inventory. Away from home, the operator reaches it through the on-demand tailnet container (the vault's `Decision-OnDemand-Tailnet-Access`: a Podman container joins as the ephemeral node `infra-agent-ondemand`, exposes a SOCKS5 proxy on loopback port 1055, and is authorized by a single-use, one-hour auth key minted from a Tailscale OAuth client).
- The vault's `Known-Issues.md` records that `Rocinante-MediaServices` has a stale tailnet entry: the guest is not on the tailnet, so its services have no Tailscale address today.

## Goals / Non-Goals

**Goals:**
- Two micro cloud-init guests, one per node, running AdGuard Home behind the existing Traefik on the addresses the LAN already uses. (Done.)
- One gitignored masterlist with two lists — deployed and planned — that one playbook run applies to both resolvers without a restart, and that wins over manual UI changes.
- One shared name per host that answers the LAN address to LAN callers and the Tailscale address to tailnet callers, with `.ts.` names kept.
- The resolvers on the tailnet with Split DNS for the internal domain, so names resolve off the home LAN; `Rocinante-MediaServices` back on the tailnet so its services answer too.
- A private vault note with a Deployed table and a Planned table, generated from the masterlist.
- A deploy path that works off the home LAN: the playbook runs from the controller, reached through the on-demand tailnet container when the operator is away.

**Non-Goals:**
- Subnet routing of the home LAN into the tailnet; the owner chose caller-aware answers instead.
- Tailscale on LAN-only guests (`nas`, `pbs-01`, `meridian`, the k3s guests): their names answer the LAN address everywhere for now.
- Managing the operator's Tailscale client (the On-Demand disconnect on the home Wi-Fi) from the repository; guides document it only.
- Public exposure of the admin page, migration of Pi-hole statistics, and any change to `compose_services`, `dns_host`, the Terraform modules or the Profiles.

## Decisions

**1. Rebuild the `dns` Stack in place, not a new Stack.**
The Stack keeps its name, so `ROLE_GROUPS`, the `dns` group and the `connection.yml` key all stay. The plan destroys exactly the two imported guests and creates the two micro guests. Alternative: a new `dns-adguard` Stack plus an archived old one. Rejected: it adds a state directory, a group mapping and a connection key for the same Role, and it leaves two Stacks that claim one Role.

**2. Micro sizing is the `small` Profile.**
AdGuard Home is one small service; 1 core, 2048 MB and a 16 GB disk cover it and the Traefik it already runs. The repository rule prefers an existing Profile before explicit overrides. Alternative: explicit `cores`, `memory`, `disk_size`, as `ai-sandbox-02` did. Rejected here: no owner override exists and no Profile change is needed. A new `micro` Profile is also rejected: a single-use Profile adds shared maintenance for two guests.

**3. The new pair takes over the old LAN addresses and MACs.**
The router and the clients keep their resolver addresses, so the cutover needs no change outside the repository. Any DHCP reservation that matches the old MACs keeps matching. Alternative: new addresses plus a router change. Rejected: it moves a setting this repository does not own and breaks client continuity.

**4. AdGuard Home runs inside the existing `routing_dns` project.**
The `routing_dns.yml.j2` template swaps the Pi-hole service for an `adguard/adguardhome` service that publishes 53 and serves its admin page to Traefik on the container's port 80. The Traefik service, its certificate files and their restore path stay untouched. Alternative: a role-owned Compose file like `hermes_agent`. Rejected: it would duplicate the Traefik service definition and its restored data files.

**5. Seed the AdGuard configuration once, then manage records through the API.**
AdGuard Home rewrites its own YAML file at runtime, so a forced template would erase filters, clients and UI settings made after the seed. This is the same seed-once lesson as the Hermes `config.yaml`. The `adguard_dns` role seeds once, restarts the container once when the seed lands, and never touches the file again. Alternative: template the whole file every run. Rejected: it fights the container's own writes and hides real UI state from the operator.

**6. Admin credentials: one password, one stored hash.**
The private vars hold the admin user, the password for API basic auth, and a bcrypt hash of the same password for the seed file. The role asserts that the hash matches the password when it renders the seed. Alternative: compute the hash on the controller at render time. Rejected: it adds a `passlib` dependency to the Ansible venv for one value that rarely changes.

**7. Records reconcile through the AdGuard API, with the file as the winner.**
The role lists what each guest serves, compares it with the rendered records, and adds or removes only the differences. No restart happens. A change made only in the admin page is removed at the next run, because the file is the source of truth. Alternative: manual edits in the admin page. Rejected: no file holds the record list then, and the two resolvers drift.

**8. Cutover: capture first, then one apply, then verify.**
The tasks read the old custom records and the old upstream resolvers before the apply, and copy them into the masterlist and the seed inputs. The apply destroys the old pair and creates the new pair; DNS is down for the minutes the clone and boot take. The Pi-hole data backup stays on the NAS until the new pair has run cleanly. Alternative: create the new pair on spare addresses, then re-point the router, then destroy. Rejected: it touches the router, which this repository does not manage, for an outage the owner accepts. (Applied and verified; the pair serves the LAN.)

**9. The vault copy rides the existing export.**
`scripts/obsidian-export.py` reads the masterlist and writes `Deployed/DNS-Records.md` as a private generated note, next to `VM-List` and `Current-Deployment`. The script's existing guards (no writes inside the repository; no writes when Proxmox is unreachable) cover the note. The rules text in `README.md`, `openspec/config.yaml`, `Guide-Obsidian-Vault` and the vault index names the note.

**10. One shared name, answered by the caller's network (the owner's Pattern 1).**
AdGuard answers `<host>.<domain>` with the LAN address to LAN callers and the Tailscale address to tailnet callers (`100.64.0.0/10`), so one URL works at home and away. The owner accepts the at-home caveat — a client that leaves Tailscale connected at home receives Tailscale addresses, which still work — and will set the Tailscale client's On-Demand disconnect for the home Wi-Fi. Alternative A: two names only, LAN plus `.ts.` (the earlier plan). Rejected: two URLs per service and Traefik rule churn on every service. Alternative B: a tailnet subnet router for the home LAN (Pattern 3). Rejected for now: it routes the whole LAN from the tailnet and adds a router to operate; revisit if the LAN-only hosts must be reachable away from home.

**11. The masterlist is its own gitignored file, `records.yml`.**
`ansible/inventory/group_vars/dns/records.yml` holds `dns_custom_records` (deployed) and `dns_planned_records` (planned or stopped); a committed `records.example.yml` documents the shape and the `.gitignore` covers the real file. Ansible loads it with the group, so no include is needed, and the AdGuard credentials stay isolated in `private.yml`. Alternative: keep the list inside `private.yml`. Rejected: the list is data the owner edits often, and mixing it with the admin password hash invites accidents; it also has no place for planned names. Alternative: the vault note as the source of truth. Rejected: the repository is the source of truth; the vault note stays generated.

**12. Dual-network names live only in client-scoped rules.**
AdGuard answers global rewrites before filtering rules, and rewrites carry no client scope, so a dual-network shared name must not exist as a global rewrite — it would shadow the client-scoped answer. Such names live as `$dnsrewrite` rules in `/control/filtering/set_rules`: one rule answers the LAN address for the LAN ranges, one answers the Tailscale address for `100.64.0.0/10`. LAN-only shared names and every `.ts.` name stay in `/control/rewrite`, where they always worked. The reconcile deletes a shadowing global rewrite on sight. Alternative: rely on rewrite-versus-filtering precedence. Rejected: unverified and fragile; keeping the two mechanisms disjoint needs no precedence guess.

**13. Managed rules sit between markers inside the custom filtering rules.**
`/control/filtering/set_rules` replaces the whole rule text, so the reconcile rewrites only the block between `# BEGIN ANSIBLE MANAGED DNS` and `# END ANSIBLE MANAGED DNS` markers and leaves manual ad-block rules untouched. Unrelated manual rules survive; managed names win. Planned names get `||name^$dnsrewrite=NXDOMAIN` rules in the same block — the router's DHCP DNS answered a stopped guest's planned name through upstream (found live during verification), so "planned" is enforced, not merely omitted. The rules use AdGuard's exact-match anchor (`|name^`), never `||name^`: the double bar also matches every subdomain, so a parent's rule answered its nested names (`contmetrics.rocinante`, `keycloak.dsh`) a second time. Found live on 2026-12-15 and fixed. Alternative: a second AdGuard instance or a config-file hack. Rejected: more moving parts for the same result.

**14. Source-IP visibility is verified first.**
AdGuard listens behind Docker's published port 53. Kernel DNAT keeps the client's source address for packets from both the LAN and `tailscale0`, so the query log should show real client IPs — the linchpin of caller-aware answers. The tasks verify this on both resolvers before anything depends on it. Found live on 2026-12-15: LAN queries kept their source address, but queries arriving over `tailscale0` reached AdGuard from the bridge address, because Docker's userland proxy answers published ports. Fix applied: the `dns_host` role sets `"userland-proxy": false` in the Docker daemon config (merged, backed up) so kernel NAT delivers the real source address; it restarts Docker, so it runs one resolver at a time. The loopback API port kept working. The heavier fallback, host networking for the `adguardhome` service, stayed unused: it would break Traefik's routing to the admin page.

**15. Tailscale on the resolvers reuses the existing role, with MagicDNS acceptance off.**
`tailscale_accept_dns: false` keeps each resolver's own upstream path independent of the tailnet, so no loop exists once Split DNS points at them. The tailnet's Split DNS for the internal domain is set once by hand in the Tailscale admin console (no API in the repository's scope) and verified by task. The two resolvers sit on different nodes, so one node down still leaves name resolution. Alternative: a dedicated resolver subscription or the tailnet's global nameservers. Rejected: Split DNS keeps the internal domain on the owner's resolvers, with their filtering.

**16. `Rocinante-MediaServices` re-joins the tailnet.**
Its stored tailnet entry is stale (the vault's `Known-Issues`: the guest is not on the tailnet). The `tailscale` role converges it when SSH works; if the stored key is rejected, one manual `tailscale up` from the Proxmox console, then the role. Its services gain Tailscale addresses with no Traefik change, because the shared names keep matching the existing `Host()` rules and the wildcard certificate. Alternative: leave it LAN-only and answer its names with the LAN address everywhere. Rejected: the media services are the main thing the owner wants off-LAN.

**17. The tailnet range opens on published service ports only.**
The `ai_sandbox` group allows `100.64.0.0/10` on the DSH SSO and Keycloak ports, matching the precedent already set by `ai_sandbox_03`'s host vars. SSH scoping stays as today. The `dns` group's 53/80/443 rules carry no source restriction, so tailnet clients are already allowed there; a task verifies rather than changes. Alternative: open the tailnet range on every port of every guest. Rejected: the exposure rule prefers source-limited openings, added per service as the masterlist grows.

**18. The vault note stays generated and becomes the readable copy.**
`Deployed/DNS-Records.md` gains a Deployed table and a Planned table, both rendered from `records.yml`. The owner reads and clicks in Obsidian; edits happen in the masterlist, not the note (its header keeps the do-not-edit warning). Promotion of a planned record is a move between the two lists plus one playbook run, and the next export reflects it. Alternative: make the note editable and sync it back. Rejected: the repository is the source of truth, and a two-way sync duplicates every guard the export already has.

**19. Deployment access rides the on-demand tailnet container.**
The playbook runs from the controller (`AzureDragon-Ansible`), which holds the per-Role keys and the gitignored inventory. When the operator is off the home LAN, the controller is reached through the existing on-demand pattern (the vault's `Decision-OnDemand-Tailnet-Access`): the Podman container `tailscale-b-ondemand` joins the tailnet in userspace mode as the ephemeral node `infra-agent-ondemand` and exposes a SOCKS5 proxy on loopback port 1055 only; the auth key is minted per run from the Tailscale OAuth client whose ID and secret live in the operator profile `.env` (`TS_PVE_ACCESS_CLIENTID`, `TS_PVE_ACCESS_CLIENTSECRET`), single-use and valid for one hour. SSH goes through the proxy with remote name resolution (`socks5h`); once Split DNS is live, the controller's shared name resolves through the proxy too. The container is stopped when the run ends, and the ephemeral node removes itself. Alternative: run Ansible from the operator Mac. Rejected: the standing rule is that Ansible runs from the controller, which holds the keys and the gitignored state. Alternative: a permanent tailnet node or a subnet router for deployments. Rejected: the owner chose ephemeral, single-use access; a standing node widens the surface for no gain.

## Risks / Trade-offs

- [DNS was down for the minutes of the cutover apply] → Applied at a quiet time; the old pair's VM backups stayed on the NAS as the rollback path. (Done.)
- [Two resolvers can drift between playbook runs] → The reconcile makes the masterlist win on both guests at every run; UI-added rewrites are removed by design; the guide says so.
- [A wrong bcrypt hash locks out the admin page] → The role asserts the hash against the password before the seed, and a task verifies the login through the reverse proxy. (Done.)
- [Docker rewrites the client source IP] → Task 9.2 verifies the query log shows real client IPs on both resolvers before anything depends on it; fallback is host networking for the AdGuard container.
- [A global rewrite shadows a client-scoped answer] → The reconcile keeps dual-network shared names out of `/control/rewrite` and deletes any it finds.
- [Tailscale left connected at home] → Answers stay correct-but-tailnet for that client; the guides document the On-Demand disconnect for the home Wi-Fi, and Task 12.4 records the behavior.
- [Roaming DNS cache] → A device that moves between home and away may hold a stale answer until its resolver cache expires. Accepted; the answer type switches with the asking network on the next query.
- [Both resolvers unreachable: off-LAN clients lose the internal domain] → One resolver per node; LAN clients are unaffected because the router points at the LAN addresses. Accepted.
- [`Rocinante-MediaServices` rejects the stored key] → One manual join from the Proxmox console, then the role converges; the vault's `Known-Issues` entry is dropped only after the re-join is verified.
- [Split DNS is a manual console step with no repository state] → Recorded as a task with a from-off-LAN verification, and named in the guides.
- [The on-demand container cannot see the controller from the network in use] → Task 10.2 proves the SSH path through the proxy before any remote run; fallback: deploy from the home LAN. (The vault's Status-Log already records one day when the Tailscale API was unreachable and the container could not start.)
- [A leaked OAuth client secret mints tailnet keys] → The client ID and secret stay in the operator profile `.env` outside the repository and are named by variable only; the keys are single-use, pre-authorized for one hour, and the node is stopped after the run.
- [Two tailnets] → Found live on 2026-12-15: a key minted from the operator's admin API token joined the resolvers to a different tailnet from the controller, bastion and ai-sandbox guests. Tailscale addresses in the masterlist are only usable from clients on the same tailnet as the guest they name, and Split DNS is set per tailnet. Task 11.0 settles which tailnet the resolvers belong to before any resolver Tailscale address enters the masterlist.
- [Live VM guard] → The `dns` guests and `coreservices` are core Roles: real runs need `-e live_apply=true`, and check mode first per `docs/ansible.md`.

## Migration Plan

Phase 1 (done): capture the Pi-hole records and upstream resolvers; fill the private inputs; rebuild the Stack; wire the inventory and playbook; deploy AdGuard Home; reconcile the records; retire Pi-hole; export the vault note.

Phase 2 (this extension):

1. Reach the controller: at home over the LAN; away, start the on-demand tailnet container and SSH through its loopback SOCKS proxy (verified before the first remote run).
2. Create `records.yml` with the deployed and planned lists; move the records out of `private.yml`; fill both lists from the vault's `VM-List` and `DNS-Records` notes.
3. Extend the reconcile to client-scoped rules; verify source-IP visibility, then LAN answers, on both resolvers from the home LAN.
4. Join `dns_01`, `dns_02` and `Rocinante-MediaServices` to the tailnet; allow the tailnet range on the DSH ports.
5. Set Split DNS by hand in the Tailscale admin console; verify from off the LAN.
6. Re-run the export so the vault note shows both tables; update the docs and the vault's hand-written notes; drop the stale Rocinante tailnet claim; refresh the architecture diagram (`build_drawio.py`, the `.drawio`, the PNG and the `Homelab-Diagram.md` note) with the tailscale containers and the Split DNS flow.

Rollback for phase 2: remove the managed rules block, re-apply the plain rewrites, and remove the Split DNS setting. LAN answers never changed, so the LAN needs no rollback.

## Open Questions

- Does the router advertise both resolver addresses to clients, or only one? Carried over from phase 1; a verification task answers it, and it changes nothing in this design.
- Which LAN-only guests, if any, should later join the tailnet for direct answers (`meridian`, `pbs-01`, the k3s guests, the NAS)? Deferred; their names answer the LAN address everywhere meanwhile.
- Do the Containarr names stay planned until a host guest exists? Deferred; they sit in the planned list without addresses until then.
