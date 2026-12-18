# Proposal

## Why

The Homelab has three separate identity setups and no shared login. DSH runs its own Keycloak in development mode over plain HTTP on the LAN. Meridian Finance bundles another Keycloak (realm `finance`) in its deploy stack. The Data Platform has none yet, and its workflow API is waiting for an issuer to validate tokens against. Each new service would add one more login server to run, patch and back up. One production-mode Keycloak, reachable over Tailscale, with one realm per platform, gives every service the same sign-in and lets the owner manage users, policies and backups in one place. Meridian and the Data Platform go first because both are being built now.

## What Changes

- Add a new Standard VM, `keycloak-01`, on the second Proxmox node (`mcrnpve`, chosen by the owner). New Terraform Stack `terraform/homelab/stacks/keycloak/` on `modules/vm-cloudinit`, cloned from the Ubuntu Golden image on that node, sized explicitly at 2 vCPU, 2048 MB, 16 GB (the `small` Profile's disk size, but not its 1 core).
- Add an Ansible group `keycloak` and run the existing `baseline`, `docker`, `compose_services` and `tailscale` roles on it. No new Ansible role is needed for the guest itself.
- Add a Compose project template `keycloak` to `compose_services`: Keycloak 26.x in production mode (`start`, not `start-dev`) plus its own PostgreSQL 16, both pinned by tag, both bound to the loopback only.
- Join the guest to the tailnet with the `tailscale` role (tag `tag:homelab`, hostname `keycloak`). Tailscale is for reach and SSH only: no `tailscale serve`, no Funnel.
- Give Keycloak one fixed name, `sso.homelab.mangolabs.co`, used from the LAN and the tailnet alike, so every client has a single issuer and a single `redirect_uri` host. The name is an internal DNS record on both AdGuard resolvers (caller-aware: LAN callers get the guest's LAN address, tailnet callers its Tailscale address), served by the standard Traefik reverse proxy with the existing Let's Encrypt wildcard certificate. The name is not published on the internet.
- Create three realms from committed JSON definitions that hold no users and no secrets: `meridian`, `dataplatform` and `homelab` (the last for homelab services and later client onboarding). The `master` realm is for administration only.
- Create, once, an administrator user (`realm-admin`, second factor required) and a regular account for the owner in each of the three realms, from gitignored private variables, with temporary passwords.
- Back up the guest: the guest joins the existing PBS backup job, and a nightly database dump is kept for 7 days on the guest.
- Add Keycloak to the monitoring service catalog (a probe of the OIDC discovery document at the `sso` name).
- Stop the vault export from writing the new Keycloak administrator login into a generated note.

No **BREAKING** changes. DSH's Keycloak, Meridian's bundled Keycloak and Meridian production keep running untouched.

## Capabilities

### New Capabilities
- `homelab/keycloak-deployment`: the whole Keycloak deployment as one capability: the additive cloud-init guest on the second node (explicit Micro-plus sizing, memory figures recorded, inventory and Baseline), production-mode Keycloak and Postgres as pinned Compose containers on loopback with secrets from private vars, backups and monitoring, LAN and tailnet reach through Traefik with nothing public, the single name `sso.homelab.mangolabs.co` with its caller-aware DNS record and wildcard certificate, and the `meridian` and `dataplatform` realms with their security baseline and administrator model.

### Modified Capabilities
None. `openspec/specs/` is still empty.

## Impact

- New files: `terraform/homelab/stacks/keycloak/`, `ansible/roles/compose_services/templates/projects/keycloak.yml.j2` (plus the standard `traefik` project), `ansible/roles/compose_services/files/keycloak/realms/*.json`, `ansible/inventory/group_vars/keycloak/` (`main.yml`, `private.example.yml`), `docs/keycloak.md`, `docs/guides/Guide-Keycloak.md`.
- Changed files: the AdGuard record masterlist `ansible/inventory/group_vars/dns/records.yml` (gitignored; the committed `records.example.yml` gets a placeholder entry), `ansible/inventory/generate.py` (`ROLE_GROUPS`), `ansible/playbooks/site.yml` (Docker, Compose and Tailscale plays name the new group and host), `ansible/inventory/group_vars/monitoring/services.yml`, `scripts/obsidian-export.py`, `docs/service-catalog.md`, `docs/proxmox-inventory.md`, `docs/security.md`, `docs/guides/Guide-Tailscale.md`, `docs/guides/Guide-SSO-and-Egress.md`, `CONTEXT.md`.
- New gitignored secrets, named by file and variable only: `keycloak_admin_password`, `keycloak_db_password`, `keycloak_owner_email`, `keycloak_realm_admin_email` and the six temporary user passwords (`keycloak_initial_passwords`) in `ansible/inventory/group_vars/keycloak/private.yml`; the Tailscale join key is minted at run time from the standing OAuth client.
- Capacity: `mcrnpve` had 1.7 GiB free and swap in use when this was drafted. The guest's full 2 GiB comes out of that (ballooning is off). The owner accepted swapping (design D4); this stays the main risk.
- Owner action that cannot be automated: the tailnet ACL grant (all tags may reach Keycloak on 443). Mail verification is off for the staging release; the SMTP relay for production is a later change. Needs the shared Cloudflare DNS token and ACME email already in `group_vars/all/private.yml` (used only for the certificate challenge).
- Work in other repos is proposed, not written: Meridian deploy (point `OIDC_ISSUER` and the dashboard client at the central issuer, retire the bundled Keycloak for staging) and Data Platform (set the workflow API's issuer URI, then drop `X-User-Id`). These need their own changes.

## Out of scope


1. Moving DSH's Keycloak (realm `dsh`) into the central server. That is a later change with its own cut-over.
2. Meridian production on the managed cloud database. It stays separate until the owner decides otherwise.
3. Registering the application clients (dashboard, API, workflow UI) in the new realms and changing those apps. They are follow-up changes in each application repo.
4. The LLM router and its SSO (the separate idea).
5. Tailnet ACL edits and the wider Tailscale hardening draft; this change only states the grants it needs.
6. High availability, clustering, external identity providers and Keycloak themes.
7. Anything on the Proxmox hosts themselves.
8. Onboarding services into the `homelab` realm, including oauth2-proxy for services that have their own login (the next change; groundwork in the vault note `Architecture/Keycloak-Service-Onboarding.md`), and the SMTP relay that production needs.
