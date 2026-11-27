# Tasks

## 1. Inventory and pre-deploy backup (no host changes)

- [ ] 1.1 Collect the host inventory listed in the spec into `docs/host-inventory.md`: `lsb_release -a`, `uname -r`, `docker version`, `docker compose version`, `which dsh` and `dsh --version`, the DSH home path, LM Studio listening address and port (`ss -ltnp`), LM Link status, `nvidia-smi`, and the architecture. Verify every field holds an observed value plus the collection date.
- [ ] 1.2 If a host DSH home or workspace exists, archive it to `/opt/dsh/backups/pre-deploy/` with a `SHA256SUMS`, test-extract it to a temporary directory, and compare file lists. Verify the lists match and the original's mtime is unchanged.

## 2. Host preparation

- [ ] 2.1 Install or verify Docker Engine with the Compose plugin, and add only the operator account to the `docker` group. Verify that `docker compose version` reports v2 and that `getent group docker` lists only the operator.
- [ ] 2.2 Create the `/opt/dsh/{app,credentials,backups}` layout with the modes from design D1, clone the repo at the release tag into `app/`, create `app/projects` owned by `10002:10002` (the DSH container user; the rootfs is read-only, so the UI writes workspaces only there), and run `gen-secrets.sh` with `SECRETS_DIR=/opt/dsh/credentials`. Verify the modes with `stat`, that uid 10002 can write a file in `app/projects`, and that `git status` is clean.
- [ ] 2.3 Add `SECRETS_DIR` handling and the fixed `net-egress` subnet to `compose.yaml`, and set `SECRETS_DIR` in `env/ubuntu.env`. Verify on macOS Podman that `pytest tests/foundation tests/manager` still passes with the default `./secrets`.

## 3. Host exposure

- [ ] 3.1 Configure LM Studio's bind address per the inventory, and add the `ufw` rules from design D2 (LM Studio port and sandbox-subnet input deny). Verify that a LAN machine cannot connect to port 1234, that a manager task in SB1 can list LM Studio models, and that `tests/foundation/test_egress.py::test_no_route_to_host` passes on Ubuntu.
- [ ] 3.2 Add `scripts/firewall.sh` (idempotent `DOCKER-USER` rules for `443` from `LAN_CIDRS`/`VPN_CIDRS`) and a systemd unit that reapplies it after Docker starts. Verify that a LAN client and a VPN client reach the proxy's HTTPS port, that a source outside both ranges cannot connect, and that the rules survive `systemctl restart docker`.

## 4. SSO web access (oauth2-proxy + Keycloak)

- [ ] 4.1 Provide TLS and the Keycloak client: `scripts/tls.sh` issues an internal certificate (SAN: the browser authority and `dsh`) for the proxy-to-DSH leg; the public certificate is the operator's existing one or ACME; create one confidential Keycloak client with redirect URI `https://<authority>/oauth2/callback` and put its id/secret in `/opt/dsh/credentials` (0600). Verify `openssl x509` shows the expected SAN and that the realm discovery URL answers 200 from the host.
- [x] 4.2 Add `net-proxy` (`198.19.0.0/24`, `internal: true`, `dsh` at `.10`), `oauth2-proxy` (Keycloak OIDC, published `127.0.0.1:8443`) and `token-gate` (DSH image, shared `dsh-run` volume); make `render.mjs` write the launch token to `/run/dsh/launch-token`, and remove the DSH host publish in favour of `DSH_HOST_ADDRESS=198.19.0.10` with `--public-url`/`--trusted-host` on the proxy authority. `oauth2-proxy` and Keycloak also join `net-egress` (egress plus Podman's requirement that a published port needs a bridged network). Verified on macOS: every service healthy, `podman port dsh-dsh-1` empty, `/` redirects to Keycloak. An edge proxy for ACME may be added in production; authorization stays in oauth2-proxy.
- [x] 4.3 Add `tests/sso/test_web_access.py` covering the HTTP-level behaviour: an unauthenticated request is redirected to Keycloak (and never serves the UI), no host port serves DSH, a foreign `Host` is refused, and the launch token never appears in proxy or gate logs. Verified on macOS; re-run on Ubuntu. DSH's authority fence itself is change 3's existing coverage.
- [x] 4.4 Run the browser flow as an operator: SSO login lands in the UI with no token handling, the workspace list loads (no "Loading workspaces..." or "Reconnecting..."), selecting a workspace works, a DSH restart keeps the session. Verified on macOS Chromium against the dev harness (plain HTTP: Chromium will not store cookies from an untrusted self-signed origin, so the TLS leg is verified with `curl` and stays in the production profile). `down -v` forcing a new invisible exchange follows from the credential-reset rule and is re-checked on Ubuntu. Outcome recorded in `docs/operations.md`.
- [ ] 4.5 Confirm confinement: search the repository, Compose files, images and every sandbox for the Keycloak client secret and both private keys. Verify nothing is found, and that only `oauth2-proxy` mounts the client secret and only the proxy/`dsh` mounts their keys.

## 5. Deploy and run the acceptance suite on Ubuntu

- [ ] 5.1 Build the images on the host, place the Anthropic key in `/opt/dsh/credentials`, run `docker compose --env-file env/ubuntu.env up -d`, and store the DeepSeek key through DSH settings. Verify all services are `healthy`.
- [ ] 5.2 Run `HOST=ubuntu COMPOSE="docker compose" ENV_FILE=env/ubuntu.env pytest tests/`, including the `ubuntu_only`, `requires_lmstudio` and `requires_anthropic` tests. Verify zero failures. Any failure is fixed in the owning change's files, re-verified on macOS Podman, then re-run here.
- [ ] 5.3 Run `tests/dsh/E2E.md` and `test_e2e_audit.py` on Ubuntu. Verify they pass.

## 6. Backup and restore

- [ ] 6.1 Implement `scripts/backup.sh` per design D3 (stop/start, per-volume tar with the credential exclusion, release metadata, `SHA256SUMS`, GPG or metadata-only credentials). Verify that a secret-value search (`grep -r` over the extracted archive, for every secret and stored key) finds nothing, and that the GPG archive is unreadable without the private key.
- [ ] 6.2 Implement `scripts/restore.sh` per design D3, with checksum verification and a confirmation prompt. Verify it refuses a tampered backup.
- [ ] 6.3 Run the full restore test from design D3 on Ubuntu (markers in every volume plus a named DSH session → backup → `down -v` → restore). Verify marker checksums match, the session is listed in the UI, and `pytest tests/` passes again.

## 7. Logs

- [ ] 7.1 Inspect the log configuration of every container (`docker inspect --format '{{.HostConfig.LogConfig}}'`) and the manager audit rotation settings. Verify each has a size and count limit, and record the computed total upper bound in `docs/operations.md`.

## 8. Documentation deliverables

- [ ] 8.1 Write `docs/operations.md`:
  - start/stop;
  - sandbox restart (CLI and fallback);
  - transfer approval;
  - token rotation (regenerate, then `up -d --force-recreate`);
  - SSO login and session lifetime (30 days, survives restarts, reset by `down -v` or an authority change);
  - the recovery path when Keycloak or the proxy is down (SSH tunnel + token URL from `logs dsh`);
  - the single-principal limit: SSO gates access, DSH does not attribute per user;
  - recovery procedures for a sandbox down, the manager down, DSH down, and LM Studio down;
  - the docker-group warning;
  - the log bound.
  Verify each procedure on the Ubuntu host as written.
- [ ] 8.2 Write `docs/credentials.md`: every credential (client token, runner tokens, Anthropic key, DeepSeek key, Keycloak client id/secret, public and internal TLS keys), where it lives, who can read it, how to create and rotate it, and how it is backed up. Verify it matches `inspect` output and the D1 layout.
- [ ] 8.3 Write `docs/upgrade-rollback.md` per design D6, including the DSH-home restore on DSH rollback and the rule to re-verify DSH facts on version bumps. Verify a dry run of the upgrade steps to the same tag completes and the suite passes.

## 9. Acceptance gate

- [ ] 9.1 Write `docs/security-validation.md` mapping every handoff §9 Phase 6 item and §10 checklist item to a test ID or documented manual check, with the Ubuntu result and date. Verify no row is unmapped or failing. Only then mark the deployment complete in `README.md` "Verified hosts".
