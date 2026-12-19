# Keycloak (central identity server)

Change: `openspec/changes/keycloak-central-sso`. Guide for daily use: `guides/Guide-Keycloak.md`.

## What it is

One production-mode Keycloak for the homelab's services, on the guest `keycloak-01` (Role `keycloak`, second node, the Micro-plus size: 2 vCPU, 2 GB, 16 GB). Keycloak and its own PostgreSQL run as containers in the `keycloak` Compose project; Traefik (the standard `traefik` project) is the only way in.

| Item | Value |
|---|---|
| Name | `https://sso.<home domain>`, the same from the LAN and from the tailnet |
| Issuer of a realm | `https://sso.<home domain>/realms/<realm>` |
| Guest | `keycloak-01`; Ansible host `keycloak_01`, group `keycloak`, SSH key `~/.ssh/HomeServer/keycloak` |
| Containers | `keycloak` (26.x) and `keycloak-postgres` (16), loopback ports only; Traefik on 80 and 443 |
| Data | Docker volume `keycloak_pgdata`; dumps in `/srv/services/keycloak/backups` |
| Tailscale | joined for reach and SSH only; nothing is published with `tailscale serve` or Funnel |

**Never change the `sso` name or the home domain.** The name is the issuer of every token and the host of every `redirect_uri`; changing it breaks every client.

## Realms

| Realm | For | Notes |
|---|---|---|
| `master` | Administering the server only | Holds the temporary bootstrap administrator and then a named administrator with a second factor |
| `meridian` | Meridian Finance | Signs in by email. Defines the public client `project-meridian-dashboard` (PKCE `S256`, audience mapper for the API) and the bearer-only audience client `project-meridian-server`. Redirect URIs are the staging host only |
| `dataplatform` | The Data Platform | No clients yet: the workflow API validates tokens against this issuer (`KEYCLOAK_ISSUER_URI`); the UI has no sign-in yet |
| `homelab` | The homelab's own services and later onboarding | No clients yet. Which services connect directly and which need oauth2-proxy: vault note `Architecture/Keycloak-Service-Onboarding` |

Every realm requires HTTPS for external requests, has brute-force protection on, self-registration off, and email verification and mail password reset off (there is no SMTP relay; production needs one, a later change). The definitions are in `ansible/roles/compose_services/files/keycloak/realms/*.json`: settings only, no users, no secrets. Keycloak imports a realm only when it does not exist, so changing a file later never resets a live realm; change a live realm in the console.

## Users

Each of the three realms gets, once, an administrator (`realm-admin`, or the administrator email in `meridian`) with the `realm-admin` role of that realm only, and one regular account for the owner. Both must change their temporary password at the first sign-in; the administrators must also set up a second factor. The values (emails and temporary passwords) are in the gitignored `group_vars/keycloak/private.yml` only. Variable names: `keycloak_realm_admin_email`, `keycloak_owner_email`, `keycloak_initial_passwords`.

The step runs with `-e compose_services_keycloak_bootstrap_users=true` on the first deployment, skips users that exist and prints only `created` or `exists` per realm and kind. Later users are added in the console.

## Deploy

Run from the controller (`~/Projects/Infrastructure/ansible`), one host at a time; the guest is a Live VM, so a real run needs `-e live_apply=true`.

1. Terraform: apply the `keycloak` Stack (one guest, nothing else changes).
2. Baseline, Docker, then the Compose project and Tailscale: `ansible-playbook playbooks/site.yml --limit keycloak_01 -e live_apply=true` (first with `--check --diff`). The first Traefik issuance uses `-e traefik_acme_staging=true`; then empty the certificate store (`sudo truncate -s 0 /srv/services/traefik/config/acme.json`) and run again without it.
3. Join Tailscale with a key minted on the controller: `--tags tailscale -e @<vars-file> -e live_apply=true --limit keycloak_01` (guide `Guide-Tailscale.md`).
4. Add the `sso` record to `dns_planned_records`; once `https://sso.<domain>` answers on the guest, move it to `dns_custom_records` and run the AdGuard play, one resolver at a time (`adguard-dns.md`).
5. First users: `-e compose_services_keycloak_bootstrap_users=true` once.
6. Replace the bootstrap administrator (below).

## Replace the bootstrap administrator

The temporary administrator in `master` exists only to get started. In the console (`https://sso.<domain>/admin/master/console/`): create a named administrator, give it the `admin` role, set up its second factor, sign in as it, then delete the bootstrap user, and remove `keycloak_admin_password` from `private.yml`. Keep a second named administrator or the recovery steps below.

## Everyday commands (on the guest)

```sh
cd /srv/services/keycloak
sudo docker compose ps
sudo docker compose logs --tail 100 -f keycloak
sudo docker compose restart keycloak
curl -s http://127.0.0.1:9000/health/ready
```

Upgrade: raise `compose_services_keycloak_image` (or the Postgres image) in the role defaults, run the play for `keycloak_01`, check `health/ready` and a sign-in, then `sudo docker image prune -f` to remove the old image (an upgrade pulls the new image beside the old one; the disk is 16 GB). Take a dump first: `sudo /usr/local/sbin/keycloak-db-dump`.

## Backup and restore

- Proxmox Backup Server: the whole guest, in the PBS job (owner adds the VM ID to `backup_vm_ids`).
- Nightly dump: the `keycloak-db-dump.timer` runs `/usr/local/sbin/keycloak-db-dump` at about 03:15; custom-format dumps in `/srv/services/keycloak/backups`, seven days kept.
- Restore into a scratch database, to inspect or to recover a realm:

```sh
sudo docker run -d --name kc-restore -e POSTGRES_PASSWORD=scratch postgres:16-alpine
sudo docker exec kc-restore createdb -U postgres keycloak
sudo docker exec -i kc-restore pg_restore -U postgres -d keycloak --no-owner < /srv/services/keycloak/backups/keycloak-<date>.dump
sudo docker exec kc-restore psql -U postgres -d keycloak -c "select name from realm"
sudo docker stop kc-restore && sudo docker rm kc-restore
```

To recover the real database, stop Keycloak, restore into the `keycloak-postgres` container instead, and start Keycloak again.

## Recovery when the console is not available

Create a temporary administrator from the guest's console, sign in, fix the account, then delete it:

```sh
read -rs KC_RECOVERY_PW && export KC_RECOVERY_PW KC_RECOVERY_USER=recovery
cd /srv/services/keycloak
sudo --preserve-env=KC_RECOVERY_USER,KC_RECOVERY_PW docker compose run --rm --no-deps \
  -e KC_RECOVERY_USER -e KC_RECOVERY_PW \
  --entrypoint /opt/keycloak/bin/kc.sh keycloak \
  bootstrap-admin user --no-prompt \
  --username:env=KC_RECOVERY_USER --password:env=KC_RECOVERY_PW
unset KC_RECOVERY_PW
```

`docker compose run` starts a one-off container from the same image and database without publishing ports; do not use `docker exec`: the command boots a server and the running Keycloak already holds ports 8080 and 9000. `sudo -E` is ignored on this guest, so pass the two variables with `--preserve-env` (values only travel as `-e NAME`, never on the command line). Keycloak must be reachable by SSH tunnel or the normal name afterwards; delete the `recovery` user in `master` when done (it is created with the `admin` role).

## Monitoring

The service catalog lists `keycloak` (tier 1) and `keycloak-01` (tier 1, ICMP and in-guest metrics): the OIDC discovery document at the `sso` name, with the certificate-expiry alert (`CertificateExpiresSoon`, under 14 days left). The `sso` name answers, so the service is `expect: up`; stopping the Keycloak container turns the probe down and starting it turns the probe back up (checked 2026-12-19).

## Exposure

The admin console is on the same name as the realms. The LAN and every tagged tailnet device can reach its login; the protection is the administrators' second factor, brute-force protection and strong passwords. If that is not enough, the first step is a Traefik rule that limits `/admin` and the `master` realm to chosen sources, or a separate admin name.
