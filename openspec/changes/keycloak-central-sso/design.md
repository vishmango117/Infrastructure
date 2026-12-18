# Design

## Context

See proposal.md for the motivation. Facts the design rests on (read 2026-12-17 from the repository, the vault and the live Proxmox API):

- **Today's identity setups.** DSH runs Keycloak in development mode on plain HTTP, LAN only, realm `dsh`. Meridian's deploy stack bundles Keycloak 26.6.0, realm `finance`, imported from a JSON file; the staging overlay runs production mode behind a proxy. The Data Platform has none; its workflow API plans to validate tokens against an issuer URI.
- **Where Meridian runs.** The staging stack publishes over `tailscale serve` on the main tailnet, so its clients already sit on the tailnet. Data Platform deploys like Meridian (SSH and Compose).
- **Repository conventions.** One Stack per Role on `modules/vm-cloudinit`; `compose_services` deploys one Compose project per template under `/srv/services/<project>/`; the `docker` role is Ubuntu-only; the `tailscale` role joins a guest and can publish one local URL with `tailscale serve`; core guests are Live VMs (real runs need `-e live_apply=true`).
- **Capacity on `mcrnpve` (2026-12-17).** 15.4 GiB total, 1.7 GiB free, 0.6 GiB swap in use, 13.0 GiB allocated to running guests. Ballooning is off, so a new guest's full memory is taken from that free figure. `pve`, the other node, is worse (0.3 GiB free, 9.7 GiB swap) and is not an alternative.
- **DNS and certificates.** Names are `<label>.<domain>` with the domain `homelab.mangolabs.co`. Both AdGuard resolvers hold one masterlist (`dns_custom_records` in the gitignored `records.yml`) and answer by caller: LAN callers get the LAN address, tailnet callers the Tailscale address. The tailnet's Split DNS for the home domain is already set. Every service guest runs Traefik, which obtains a Let's Encrypt wildcard (`*.<domain>`) by Cloudflare DNS challenge, so a new label needs no new certificate. The Cloudflare token and ACME email are in `group_vars/all/private.yml`.
- **Token issuer.** A Keycloak issuer is fixed by its public host name; changing it later breaks every client. DSH's own notes record the same trap (the `aud` claim and the host name must match what the browser uses).

## Goals / Non-Goals

**Goals:**
- One production-mode Keycloak reachable from the LAN and the tailnet by one name, `sso.homelab.mangolabs.co`, that never changes, so there is one issuer and one `redirect_uri` host.
- Three realms (`meridian`, `dataplatform`, `homelab`) that can be added to without redesign, each with an administrator and the owner's regular account from day one.
- Built entirely with existing roles and conventions, so there is no new Ansible role to maintain.
- Backups and a monitoring probe from day one, since every service will depend on this login.

**Non-Goals:**
- Migrating DSH or Meridian onto it, or editing their repositories (follow-up changes).
- High availability. One guest on one node; a node outage means no sign-in. See Risks.
- Publishing to the internet (no public DNS record, no router rule, no Funnel).

## Decision record

| Q | Question | Options considered | Owner's answer / result |
|---|---|---|---|
| Q1 | Scope of the server | Homelab only; homelab plus Meridian production | "Main authentication server for all services wherever possible", starting with Meridian and Data Platform. Assumption: homelab and staging services only; Meridian production on its managed database stays out (proposal, out of scope 2). |
| Q2 | Which Proxmox node | `pve`; `mcrnpve`; k3s | **Owner: `mcrnpve`.** It is also the only node on the tailnet and already holds the controller, DNS-02, bastion, monitoring and PBS. |
| Q3 | Guest size | `small` Profile (1 core, 2 GiB, 16 GB); 2 cores, 2 GiB, 16 GB; 3 GiB | Owner asked for a small VM. Chosen: the owner's Micro-plus tier (2 vCPU, 2048 MB, 16 GB), set explicitly. One core makes Keycloak's start slow; 3 GiB does not fit the node. Disk: see Q12. **Memory superseded for apply by the headroom gate (see Risks).** |
| Q4 | Operating system and runtime | Ubuntu Golden image with Docker; Debian with Docker; Podman | Ubuntu Golden image on `mcrnpve` with Docker and Compose. The `docker` role is Ubuntu-only and every other service guest runs this way. Owner asked for "containers": satisfied by Compose. |
| Q5 | How clients reach it, and the issuer host | Tailnet name by Tailscale Serve; `keycloak.<domain>` through Traefik; `sso.<domain>` through Traefik with caller-aware DNS | **Owner (revised 2026-12-17): `sso.homelab.mangolabs.co`**, one name for LAN and tailnet, so the issuer and every `redirect_uri` are the same everywhere. It replaces the earlier tailnet-name-only answer (a Tailscale Serve name that only tailnet devices could use). Cost: clients depend on the homelab resolvers (see Risks); in return Tailscale HTTPS certificates and `tailscale serve` are no longer needed. |
| Q6 | Database | PostgreSQL container in the project; shared Postgres; embedded H2 | Dedicated PostgreSQL 16 container in the same project (same major version Meridian uses). H2 is for development. A shared database would couple Keycloak's uptime to another service. |
| Q7 | Realm layout | One realm per platform; one realm for all; realm per environment | **Owner (revised 2026-12-17): three realms**: `meridian`, `dataplatform`, and `homelab` for the homelab's own services and later client onboarding (Grafana, Proxmox, Immich and so on, see the vault note `Architecture/Keycloak-Service-Onboarding.md`). Environments (staging, production) become separate clients or later realms. Meridian realm name answered in D1: `meridian`. |
| Q8 | Backups | PBS job only; dump only; both | Both: the guest joins the PBS job (whole-guest restore), plus a nightly `pg_dump` kept 7 days (restore a single realm or a corrupt database without rolling back the guest). |
| Q9 | Bootstrap and break-glass | Keep the bootstrap admin; named admin with a second factor; no break-glass | Temporary bootstrap admin from `private.yml`, replaced by a named admin with a second factor, bootstrap deleted. Break-glass: the container's `kc.sh` command from the guest console. |
| Q10 | Exposure of the admin console | Same host name as the realms; separate admin host; path filter | Same host name for now, protected by the admin's second factor and brute-force protection. With the LAN and every tagged device able to reach it, a path filter for `/admin` and the `master` realm in Traefik, or a separate admin host, is the first hardening step. |
| Q11 | Firewall shape | SSH only; 22, 80 and 443 from LAN and tailnet | Ports 22, 80 and 443 from the LAN range and 100.64.0.0/10, like every other Traefik guest. Nothing else. |
| Q12 | Boot disk size | 20 GB (first draft); 16 GB; 12 GB | **Owner: 16 GB** (the first 20 GB was padding, not a calculation). Expected use is about 5 to 6 GB: Ubuntu base about 3.5 GB, Keycloak and Postgres images about 1 GB, cAdvisor and node exporter images about 0.2 GB, database and dumps well under 0.5 GB, logs and apt cache the rest. Measured reference: `monitoring-01` (7 containers, 3 GB of images, one of them 2 GB Grafana) uses 6.6 GB. Image upgrades leave old layers until pruned, which the guide covers. |

### Owner decisions (answered 2026-12-17)

| ID | Decision | Options | Recommendation |
|---|---|---|---|
| D1 | Realm name for Meridian | `meridian` or keep `finance` | **Answered: `meridian`.** Meridian's follow-up change updates its `OIDC_ISSUER` and clients. |
| D2 | Outgoing mail for Meridian's verified registration | Real SMTP relay; Mailpit; verification off | **Answered: verification off for the staging release** (`verifyEmail` and password reset by mail stay off in the realm). **Production needs SMTP**: a separate later change adds the relay and turns both on. Not in this change's scope. |
| D3 | Tailnet grants | Which tags may reach `keycloak` on 443 | **Answered: all tags** (every tailnet device with a tag may reach 443). Services with their own login that cannot speak OIDC will be put behind **oauth2-proxy**, added by the owner later. LAN devices reach it directly on the `sso` name. Consequence: the admin console is reachable from the whole LAN and from every tagged device, so the admin's second factor and brute-force protection carry the protection (Risks). Owner step in the admin console; read the tag names from the live policy when writing the grant (the hardening draft says `tag:meridian-uat`, live says `tag:meridian-staging`). |
| D4 | Go or no-go when the headroom gate trips | Stop; free memory first; accept swap | **Answered: accept swap.** The gate still reads and records the node's figures, but no longer stops the apply. If the node is out of memory enough to put running guests at risk (see Risks), stop and tell the owner anyway. |
| D5 | Administrator and regular users in each realm | Realm-local admin; admin in `master` only; no users | **Answered 2026-12-17: an administrator user and a regular account (the owner's email) in all three realms.** Assumptions: the administrator is a realm-local user `realm-admin` with the `realm-admin` role of that realm's management client, second factor required at first sign-in, so it can manage only its realm; the `master` administrator stays separate (task 6.5). Its email address comes from `keycloak_realm_admin_email` (an alias of the owner's address is fine), because `meridian` uses email as the user name and two users cannot share an address. Temporary passwords, forced change at first sign-in; no mail is sent. **Answered 2026-12-18: the owner supplied the administrator mailbox (a separate address, not the owner's own); the agent generated the six temporary passwords and the secrets, kept the full `private.yml` outside the repository, and stored the sign-in values in the vault `Security` note at the owner's request (the owner changes them at the first sign-in, then removes them from the note).** |
| D6 | Meridian staging's sign-in client and issuer | Read them from the central `meridian` realm; Meridian deploy repo changes them | **Answered 2026-12-17 (owner): Meridian staging refers to `sso.homelab.mangolabs.co` instead of its bundled Keycloak.** The `meridian` realm JSON therefore defines the dashboard and API clients (from Meridian's `finance-realm.json`, public client only, no test users). Meridian's deploy repo (draft staging work) drops the bundled Keycloak from the staging overlay, points `OIDC_ISSUER` at `https://sso.homelab.mangolabs.co/realms/meridian`, removes the `/auth` routes and makes the realm and SMTP steps production-only. Data Platform: its service enables issuer validation through `KEYCLOAK_ISSUER_URI` and the dev compose points at `https://sso.homelab.mangolabs.co/realms/dataplatform`; it has no deployed staging stack yet and its UI has no sign-in code. |

## Decisions

### Build the guest from existing parts
A Stack copied from `bastion` (explicit cores, memory and disk instead of the `small` Profile) creates the guest. The Ansible side adds only a group, group variables and one Compose template. This keeps the change reviewable and means a rebuild is `terraform apply` plus the standard playbook.

### Keycloak and Postgres as one Compose project
`compose_services` already renders projects from `templates/projects/<name>.yml.j2` and reads secrets from `compose_services_env`. The `keycloak` template defines two services:

- `postgres` (16, named volume, no published port, `mem_limit` about 384 MB, `shared_buffers` kept small).
- `keycloak` (26.x pinned, command `start`, which builds on each boot; `--optimized` is a later tuning step), `KC_DB=postgres`, `KC_HTTP_ENABLED=true`, `KC_PROXY_HEADERS=xforwarded`, `KC_HOSTNAME=https://sso.homelab.mangolabs.co`, `KC_HEALTH_ENABLED=true`, `JAVA_OPTS_KC_HEAP=-Xms256m -Xmx768m`, `mem_limit` about 1 GB, ports `127.0.0.1:8080` and `127.0.0.1:9000` only.

### Traefik, the name and the certificate
The standard `traefik` project is added to the guest (as on every service guest, `docs/guides/Guide-Docker-and-Compose.md`): `compose_services_projects: [keycloak, traefik]`, `compose_services_host_label: sso`, one route `{name: keycloak, hosts: [sso], backend: "http://127.0.0.1:8080"}`, `CF_DNS_API_TOKEN` from the shared private variable. Traefik terminates TLS with the existing Let's Encrypt wildcard for the home domain, which already covers `sso`, and sets `X-Forwarded-Proto` and `X-Forwarded-For`, which `KC_PROXY_HEADERS=xforwarded` trusts. Only the `sso` host is routed, so there is no second name and no second issuer. Traefik gets a memory limit of about 128 MB. The first issuance on this guest uses `traefik_acme_staging=true`, then `acme.json` is emptied and the guest redeployed for the production certificate (five identical certificates a week is the limit).

### One name, two answers: DNS
One entry in `dns_custom_records` (host `sso`, target `keycloak-01`, the guest's LAN address and its Tailscale address) is reconciled onto both AdGuard resolvers by the existing play. Callers on the LAN get the LAN address; callers in `100.64.0.0/10` get the Tailscale address. The entry starts in `dns_planned_records` (NXDOMAIN) and is promoted once Traefik answers, so no client is pointed at a guest that is not up. Nothing is created in Cloudflare except the temporary challenge records. `records.example.yml` gets a placeholder entry; the real addresses stay in the gitignored `records.yml`.

### Tailscale is for reach and SSH only
The `tailscale` role joins the guest (`tailscale_hostname: keycloak`, `tailscale_accept_dns: false`, `tailscale_serve_target` left empty). Funnel is never used. The tailnet reaches the guest's Tailscale address on 443 through the tag grant (D3). The earlier plan to publish through `tailscale serve` is dropped, which also removes the open question about forwarded headers behind Serve.

### Realms from secret-free JSON, imported once
Three realms: `meridian`, `dataplatform`, `homelab`. `ansible/roles/compose_services/files/keycloak/realms/<realm>.json` holds realm settings, roles and security defaults (HTTPS required, brute-force protection, no self-registration; email as username for `meridian`). Keycloak's `--import-realm` skips a realm that already exists, so the file is a starting point, not a reset button. Users, clients and client secrets are created through the admin console or by later per-application changes, so nothing secret is committed. Meridian's `finance-realm.json` is a reference for the `meridian` settings but is not copied wholesale (it carries development users). The `meridian` definition also carries the two clients Meridian staging signs in with (D6): `project-meridian-dashboard` (public SPA client, PKCE `S256`, redirect URIs, web origins and post-logout URIs `https://meridian.homelab.mangolabs.co` and `.../*`, audience mapper adding `project-meridian-server` to the access token) and `project-meridian-server` (bearer-only, the API's audience). Both are public configuration, not secrets, so they live in the realm JSON; Meridian's staging stack no longer runs its own Keycloak and takes `OIDC_ISSUER=https://sso.homelab.mangolabs.co/realms/meridian`.

### Users in each realm
Users are not part of the realm JSON (it must hold no secrets). A short idempotent step in the `compose_services` role runs `kcadm.sh` inside the Keycloak container on the first deployment only (`-e compose_services_keycloak_bootstrap_users=true`), using the bootstrap administrator, with `no_log`. For each of the three realms it creates a user only if absent: `realm-admin` (role `realm-admin` of the realm's management client, required action to configure a second factor and update the password, email from `keycloak_realm_admin_email`) and the owner's account (email from `keycloak_owner_email`, `emailVerified` true, required action to update the password). Passwords are the temporary values in `keycloak_initial_passwords` in `private.yml`. After the first sign-in the owner changes them, so a re-run never resets anything (it skips existing users). Later users are managed in the console. The step must run before the bootstrap administrator is deleted (task 6.5).

### Backups
`pg_dump` runs from a systemd timer on the guest into `/srv/services/keycloak/backups/`, pruned to 7 days. The whole guest is added to `backup_vm_ids` of the existing PBS job (an apply on the `pbs` Stack, which is owner-approved work and not part of the guest's own plan).

### Documentation and the vault
A new `docs/keycloak.md` describes the guest, issuer, realms and recovery. The export script is changed so it never writes the Keycloak administrator login into the generated note (Known Issues already records that it does so for the DSH Keycloak).

## Risks / Trade-offs

- **[Memory] `mcrnpve` had 1.7 GiB free and swap in use; this guest asks for 2 GiB with ballooning off.** → The owner accepted swapping (D4). Effect: the node's other guests (controller, DNS-02, bastion, monitoring, PBS) may swap more and slow down; the node is not protected from running out. The gate records free memory, swap and allocated memory before the apply and again after boot; the monitoring guest's memory and swap panels are watched for a day. Container limits cap Keycloak (heap 768 MB). If swap use rises past what the node holds or a guest is OOM-killed, shut the Keycloak guest down and ask the owner. The long-term fix, right-sizing guests or adding RAM, is not part of this change.
- **[Disk] 16 GB leaves roughly 10 GB free at first.** → Upgrades pull a new image beside the old one, so the upgrade steps in `docs/keycloak.md` end with `docker image prune`; the monitoring guest's disk-usage alert covers the guest. Growing the disk later is a Stack variable change plus a filesystem resize, not a rebuild.
- **[Single point of failure] One guest on one node: if `mcrnpve` or the guest is down, nobody signs in to anything that uses Keycloak.** → Existing sessions keep working until tokens expire; PBS plus the nightly dump make a rebuild a matter of minutes; the monitoring probe alerts at tier 1. Services that must work when identity is down (the PVE console, SSH, DNS) deliberately do not use Keycloak.
- **[Resolver dependency] Sign-in by name depends on AdGuard.** If both resolvers are down, clients cannot resolve `sso` (cached answers help for a while). → Two resolvers on two nodes; DNS already underpins every other name. Client hosts and their containers must use the homelab resolvers (LAN router setting; tailnet Split DNS): check this for the Meridian staging and Data Platform hosts in task 5.9. A client host whose container uses a different resolver cannot reach the issuer.
- **[Issuer lock-in] `sso.homelab.mangolabs.co` is the issuer forever.** → The name does not depend on the guest, its address or the tailnet, so the guest can be rebuilt or moved without touching clients. Changing the name, or the home domain, breaks every client; the guide says never to.
- **[Admin console on the same name] With the LAN and every tagged tailnet device able to reach the name (D3), the admin login is open to all of them.** → Second factor on the admin, brute-force protection, a strong admin password. First hardening step if this is not enough: a Traefik rule that allows `/admin` and the `master` realm only from chosen sources, or a separate admin host. Not in this change.
- **[Certificate] Wildcard issuance depends on the Cloudflare token and Let's Encrypt limits.** → Staging first, then production; the existing wildcard on other guests proves the token works. Renewal is automatic in Traefik and its health is covered by the monitoring probe's certificate expiry check.
- **[Image build] Keycloak's `start` re-augments on each boot and is slower than `--optimized`.** → Acceptable at this scale; revisit if startup exceeds the health check timeout.
- **[Tag grants] The standing key tags the guest `tag:homelab`; the hardening draft may define a narrower tag later.** → No change now; the grant list in D3 is the migration point.

## Migration Plan

1. Answer D1 to D4; run the headroom gate.
2. Create the guest (Terraform), then Baseline, Docker and Compose in check mode, then a real run with `live_apply=true`, one host.
3. Join the tailnet, add Traefik with the staging then production certificate, promote the DNS entry, and verify the discovery document at the `sso` name from a LAN client, from the Mac on the tailnet and from the Meridian staging host.
4. Import the three realms; create the realm administrators and the owner's accounts; replace the bootstrap admin.
5. Add backups and the monitoring probe; test a restore.
6. Hand over: follow-up changes register clients in each realm and switch Meridian staging and the Data Platform to the central issuer. DSH moves later.

**Rollback:** nothing else depends on the guest until step 6. Destroy the guest with its Stack (`terraform destroy` on `keycloak` only), remove the host from the inventory and the tailnet (`tailscale logout`, delete the machine in the admin console), move the `sso` entry back to the planned list (or delete it) and re-run the AdGuard play, remove the `keycloak-01` SSH alias and the monitoring entry. Existing Keycloak instances are unaffected at every step.
