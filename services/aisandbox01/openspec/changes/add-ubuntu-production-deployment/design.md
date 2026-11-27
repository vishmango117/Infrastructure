# Design

## Context

- Changes 1–4 deliver a stack verified on macOS Podman (arm64, rootless). Ubuntu runs rootful Docker Engine on amd64 (assumed; confirmed by the inventory).
- The host already runs LM Studio, which owns the GPU. LM Link status is unknown. A host DSH install may exist.
- Relevant facts from earlier designs:
  - all data lives in named volumes;
  - DSH stores credentials at `$DSH_HOME/.credentials.yaml` on the `dsh-home` volume;
  - DSH session storage migrates forward and never rewrites older generations, so an older DSH refuses newer formats.
- Compose file secrets outside Swarm are bind mounts that keep host file ownership and mode (Compose's `uid`/`gid`/`mode` are not applied). Change 2 therefore uses secrets readable by the container user (see change 2 design D6).

## Goals / Non-Goals

**Goals:**
- Deploy the verified stack unchanged except for the env file.
- Close host-level exposure gaps that Compose cannot express.
- Make backup and restore boring and tested.
- Publish the handoff deliverables 6–8.

**Non-Goals:**
- Importing sessions from an existing host DSH (deferred; see Open Questions).
- Remote access beyond SSH tunnelling.
- Off-host backup replication.
- Monitoring and alerting stacks.
- GPU passthrough.

## Decisions

### D1. Host layout

```
/opt/dsh/
├── app/            # git checkout at release tag; owned by operator
├── credentials/    # SECRETS_DIR; 0700 root:operator; files 0644 inside (container UIDs must read them)
└── backups/        # pre-deploy/, <timestamp>/ ; 0700
```

`compose.yaml` takes secret paths from `${SECRETS_DIR:-./secrets}`. `env/ubuntu.env` sets `SECRETS_DIR=/opt/dsh/credentials`.

**Why 0644 files in a 0700 directory:** the directory blocks other host users. Inside each container only that container's own secrets are mounted, so the "other" read bit exposes nothing extra.

**Alternative:** `chown` each secret to its container UID. Rejected: it couples host files to image UIDs and breaks on rootless Podman's UID mapping.

### D2. Firewall

- `net-egress` gets a fixed subnet, `198.18.0.0/24` (DSH and proxy egress; container range per change 1 design D9).
- LM Studio must listen on an address reachable from the Docker bridge (`0.0.0.0` or the bridge gateway IP, as recorded in the inventory).
- `ufw` rules:
  - `allow from 198.18.0.0/24 to any port 1234 proto tcp`
  - `deny 1234/tcp` (applies to everything else).
- Container-to-host traffic traverses `INPUT`, so `ufw` applies.
- Sandbox subnets must not reach host services through their bridge gateway address (change 1 design D6, "Host isolation"): `ufw deny from` each of `198.18.1.0/24`…`198.18.4.0/24` to any. Docker's embedded DNS lives inside the container namespace, so no DNS exception is needed on the host.
- The only published UI port is Traefik's HTTPS listener (`443`); the DSH listener is not published at all (D7). Docker's published ports bypass `ufw`'s `INPUT` rules, so source filtering goes in the `DOCKER-USER` chain: accept `443` from `LAN_CIDRS` and `VPN_CIDRS`, drop everything else. A small idempotent script `scripts/firewall.sh` applies the rules, and a systemd unit reapplies them after Docker restarts. `LAN_CIDRS` and `VPN_CIDRS` come only from the gitignored `env/ubuntu.env` (real ranges must not be committed).
- Verification uses a second machine on the LAN (or `nmap` from another host).

### D3. Backup and restore scripts (bash, no new dependencies)

**`backup.sh`:**
1. Write the release tag (`git describe`) and a copy of the env file into `/opt/dsh/backups/<ts>/`.
2. Run `$COMPOSE stop` for a consistent SQLite and session state. This means a short planned downtime.
3. For each volume (`ws-*`, `home-development`, `manager-state`, `manager-logs`, `dsh-home`), run `tar` through a throwaway container using the pinned sandbox base image, with the volume mounted read-only. The `dsh-home` archive excludes `.credentials.yaml`.
4. Run `$COMPOSE start`.
5. Write `SHA256SUMS`.
6. If `BACKUP_GPG_RECIPIENT` is set, write a `gpg --encrypt` archive of `SECRETS_DIR` plus `.credentials.yaml`. Otherwise write `credentials.meta` with file names and SHA-256 fingerprints only.

**`restore.sh <dir>`:**
1. Verify `SHA256SUMS`.
2. `$COMPOSE down`.
3. Remove and recreate the listed volumes, then untar into them.
4. Optionally decrypt credentials (the operator supplies the GPG key interactively).
5. `$COMPOSE up -d`.

Both scripts refuse to run without confirmation when volumes would be overwritten.

**Restore test:** marker files in each volume plus a named DSH session → backup → `down -v` → restore → verify markers by checksum, confirm the session is listed in the UI, then run the full suite.

### D4. Log bounds

- Container logs use `json-file` with `max-size: 10m` and `max-file: 5` per service, already set by the change 1 anchor and verified here for every service.
- Squid access logs go to stdout.
- The manager audit log is 10 MB × 10 (change 2).
- The documented bound is the sum, roughly 9 services × 50 MB + 100 MB.

### D5. Acceptance on Ubuntu

1. Build images on the host (amd64) from the same pinned digests.
2. Run `pytest tests/` with `COMPOSE="docker compose"` and `ENV_FILE=env/ubuntu.env`. The `ubuntu_only` tests are enabled by `HOST=ubuntu`.
3. Run E2E.md and `test_e2e_audit.py`.
4. Run the `requires_lmstudio` and `requires_anthropic` tests with real services.

`docs/security-validation.md` is a table: handoff item → test ID → result → date. It also covers the §9 Phase 6 items that have no automated test:
- credential retrieval by sandbox processes: covered by the key-absence tests;
- the Docker socket: covered by the foundation tests.

### D6. Upgrade and rollback

- Releases are git tags; images are rebuilt from tagged Containerfiles with pinned digests.
- Upgrade: backup → `git checkout <new-tag>` → `$COMPOSE build` → `up -d` → full suite.
- Rollback: `git checkout <old-tag>` → build → `up -d`. If the DSH version changed, restore `dsh-home` from the pre-upgrade backup first, because the session format is forward-only.
- The DSH version is bumped only in its own release, after rerunning change 3's verification tasks 1.x.

### D7. SSO web access (oauth2-proxy + Keycloak)

Change 3 exposed DSH directly with its launch token. Production replaces that with SSO, because the token is a single shared process credential and every DSH API call requires an authenticated peer (`dsh-client-connection`).

**Topology**

```
browser --https--> oauth2-proxy --OIDC--> keycloak
                     |  |                 (login, token, userinfo)
                     |  +--> token-gate :8081 --originating request--> dsh :3080 (TLS)
                     |                    (server-side token exchange)   [net-proxy]
                     +------ authenticated traffic ------------------> token-gate
```

- One internal network `net-proxy`, `198.19.0.0/24` (second RFC 2544 range, same rationale as change 1 design D9): `dsh` `.10`; the proxy, gate and Keycloak take addresses above `.100`.
- `dsh` keeps `net-egress` for model traffic but binds `198.19.0.10` via `DSH_HOST_ADDRESS` (already supported by `render.mjs`), so it publishes no host port. `net-proxy` is `internal: true` and lists only the services that must talk to DSH.
- `oauth2-proxy` and Keycloak *also* join `net-egress`, for two independently verified reasons: they need egress, and **Podman creates published-port proxies only for containers that have a bridged network** — on an internal-only network the published port silently never listens. `net-egress` must be listed first.
- DSH starts with `--public-url https://<authority>/` and `--trusted-host <authority>`; the proxy forwards the browser `Host` unchanged, so DSH's authority check passes and its session cookie is scoped to the public authority. `DSH_TRUSTED_HOSTS` carries the same value.
- In production an edge (Traefik or equivalent, operator's choice) may terminate ACME TLS and redirect 80, but authorization belongs to oauth2-proxy: a single reviewed component, no third-party Traefik OIDC plugin.

**Split-horizon endpoints.** The browser must reach the identity provider at a URL it trusts, while the proxy reaches it inside the network; a deployment behind NAT cannot use one URL for both. The browser-facing `oidc-issuer-url`, `login-url` and `redirect-url` use the public authority; `redeem-url`, `oidc-jwks-url` and `profile-url` point at the in-network Keycloak service. `--skip-oidc-discovery` is required because the discovery document would otherwise advertise only the public URLs. The public issuer must be resolvable from the proxy for the `iss` check.

**Traefik + oauth2-proxy, not a third-party Traefik OIDC plugin.** Both are boring, widely deployed, and keep the client secret in one place.

**Token bootstrap, performed server-side.** DSH's only browser auth is the launch token → signed cookie; there is no switch to disable it. `render.mjs` already spawns DSH, so it parses the `dsh web: …?token=…` line and writes the token to `/run/dsh/launch-token` (0600) on the shared `dsh-run` volume. `token-gate` is the DSH image re-run as `node /opt/dsh-profile/token-gate.mjs`: on `GET /` without a DSH cookie it reads the token, performs the `GET /?token=…` exchange **itself**, forwards the `Host`, and returns DSH's `Set-Cookie` to the browser with a `302 /index.html`. The token therefore never enters a browser URL, a response body or the proxy's access log (verified: gate and proxy logs contain zero occurrences of the token). Traefik/oauth2-proxy route `/` through the same auth, so the exchange happens only after SSO.

**The gate is a full proxy.** It relays WebSocket upgrades (`server.on('upgrade')` → 101 + socket piping);
without that the UI sits in "Reconnecting..." and never resolves workspace state. The exchange request is
issued with `http(s).request` and an explicit `Host`, because Node's `fetch` drops that header and DSH would
bind the session cookie to its internal address. The gate code is baked into the image, so editing
`token-gate.mjs` requires `up -d --build`.

**TLS on both legs.** The public leg terminates TLS with a certificate the browser trusts (ACME or the operator's certificate). DSH serves TLS on `net-proxy` from an internal certificate issued by `scripts/tls.sh` (openssl, SAN = authority + `dsh`), mounted read-only; the gate's upstream is `https` and skips verification only for that internal hop. This is what makes DSH mark its session cookie `Secure`; a proxy cannot add that flag for it.

**OAuth client settings that are not optional.** Keycloak's token must carry an `aud` claim: oauth2-proxy rejects a token without one (`audience claims [aud] do not exist in claims`). The realm therefore ships an `oidc-audience-mapper` for client `dsh`. If the realm enforces PKCE, the proxy must send a challenge (`--code-challenge-method=S256`), and the proxy cookie must be `SameSite=Lax`: the provider callback is a cross-site top-level navigation, and `Strict` makes every login fail with `403` after the redirect.

**Session behavior (verified locally).** The cookie is signed by the persistent `client-connection/browser-session` grant in `.credentials.yaml`, host-and-port bound, `HttpOnly`, `SameSite=Strict`, 30 days (`cookieMaxAgeDays`). A DSH restart keeps the session — verified: after `podman restart dsh-dsh-1`, reloading landed on `/index.html` with no login and no re-exchange. `down -v` (new secret) or an authority change forces a new exchange, which the gate performs invisibly on the next visit.

**Local harness.** `compose.sso-dev.yaml` runs Keycloak (`start-dev`, realm imported from `proxy/keycloak/realm-dsh.json`, admin/admin, user operator/operator) plus oauth2-proxy and the gate against the macOS stack. It serves **plain HTTP** on `127.0.0.1:8443`: Chromium refuses to store cookies from an origin whose certificate it does not trust, so a self-signed TLS harness cannot be driven end-to-end in a browser. TLS, `Secure` and the `SameSite` attribute stay in the production profile; the harness is never a production artifact.

**Keycloak.** One confidential client per deployment: redirect URI `https://<authority>/oauth2/callback`, standard scopes, audience mapper, optional group claim to restrict who may enter. Client id and secret live in `/opt/dsh/credentials` (0600) and reach oauth2-proxy as env/secret files only.

**Limits.** DSH has a single owner principal; SSO gates access, it does not create per-user DSH accounts or attribute sessions.

## Risks / Trade-offs

- [`compose stop` during backup interrupts running tasks] → Backups are scheduled when idle and documented. Running tasks end as `lost`.
- [The Docker group is root-equivalent on the host] → Only the operator account is in it; documented in `operations.md`.
- [amd64 vs arm64 differences (SB3 toolchains, the Claude payload)] → Expected to surface in the D5 run. Fixes go back into the earlier changes' files and are re-verified on macOS before the Ubuntu rerun.
- [LM Studio must bind beyond loopback for container reach] → Mitigated by the D2 firewall and verified from a LAN host.
- [SSO gate is the only door; a bug there exposes the UI] → DSH's own token cookie still applies behind it, the listener is unpublished, and `forwardAuth` is the single reviewed middleware.
- [Bootstrap reads a per-process token] → The gate performs the exchange itself and only ever returns a `302` plus DSH's cookie; the token is never in a browser URL, a body or a log. If the gate is down, users fall back to the token URL from `logs dsh`, documented in `operations.md`.
- [Traefik skips verification on the proxy-to-DSH hop] → That hop never leaves `net-proxy`; the public leg keeps real verification.
- [Keycloak outage locks out the UI] → Fail closed by design; the recovery path (token URL over an SSH tunnel) is documented.
- [Existing host DSH or LM Studio processes conflict on ports] → The inventory records listening ports; pick a free `DSH_PORT`.

## Migration Plan

1. Inventory and pre-deploy backup (no host changes).
2. Docker/Compose verification and installation.
3. `/opt/dsh` layout and secrets.
4. Firewall.
5. TLS material and Keycloak client, then proxy services.
6. Deploy at a tag.
7. Run the full suite.
8. Restore test.
9. Publish the report.

Rollback before go-live: `$COMPOSE down` (keep volumes), remove the `ufw` rules, and restore the pre-deploy DSH backup if anything touched it (nothing should).

## Open Questions

- Should sessions from an existing host DSH be imported into the containerised DSH later? Answering does not change this change's specs or tasks; it would be a follow-up change.
