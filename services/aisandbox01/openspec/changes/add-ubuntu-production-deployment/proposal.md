# Proposal

## Why

Changes 1–4 are verified on Podman Desktop (macOS). The target is the Ubuntu host with the RTX 5090, LM Studio and possibly an existing DSH install. Handoff phases 1 and 7, plus its non-negotiables, require on that host:
- an inventory and a backup before anything changes;
- host-level protection of the inference endpoint;
- tested backup and restore;
- bounded logs;
- documented recovery, upgrade and rollback;
- no completion claim until the acceptance and security tests pass there.

Change 5 of 5. It depends on `add-claude-delegation`.

## What Changes

- Record a host inventory before deployment: OS, kernel, Docker Engine/Compose, existing DSH version and home, LM Studio bind address and LM Link status, GPU driver. Back up any existing DSH home and workspace so they can be restored, without modifying them.
- Deploy the stack under `/opt/dsh`:
  - `app/`: a checkout at a release tag;
  - `credentials/`: secrets, mode 0700;
  - `backups/`.
  Use `env/ubuntu.env` and Docker Engine. All persistent data stays in named volumes.
- Restrict LM Studio's port on the host firewall to the stack's egress subnet, give `net-egress` a fixed subnet for that rule, and publish no other host port except the SSO proxy's HTTPS listener, limited to the operator's LAN and VPN source ranges with `DOCKER-USER` rules.
- Expose the DSH Web UI through single sign-on instead of its launch token:
  - a Traefik reverse proxy terminates TLS and forwards to an OIDC gate (oauth2-proxy) backed by the operator's Keycloak realm;
  - the DSH listener is no longer published on any host interface and is reachable only from the proxy on a dedicated internal network, where it serves TLS so its session cookie is `Secure`;
  - a small token-bootstrap sidecar performs DSH's one-time launch-token exchange behind the same SSO, so users sign in with Keycloak only and never handle a token;
  - `--public-url` and `--trusted-host` are set to the browser-facing authority.
- Document the limit: SSO gates access, while DSH keeps one owner principal and attributes nothing per user.
- Add `scripts/backup.sh` and `scripts/restore.sh`. Volume backups exclude plaintext credentials; credentials are written only as a GPG-encrypted archive when a recipient is configured, otherwise as metadata only. Run a full restore test on the host.
- Verify log rotation for every service and the manager audit log.
- Run the complete acceptance suite on Ubuntu, including the tests marked `ubuntu_only`, and publish `docs/security-validation.md`. It maps handoff §9 Phase 6 and the §10 checklist to test results.
- Deliver the operations docs:
  - `docs/operations.md`: start/stop, sandbox restart, transfer approval, token rotation, recovery procedures;
  - `docs/credentials.md`: environment and credential setup guide;
  - `docs/upgrade-rollback.md`.

## Capabilities

### New Capabilities

- `deployment-operations`: Operating the deployment on its production host. Covers the pre-deployment inventory and backup, host exposure limits, backup and restore, log retention, upgrade and rollback, and the acceptance gate that must pass before the deployment is declared complete.
- `dsh-web-access`: Single-sign-on access to the DSH Web UI. Covers the SSO-only entry, the unpublished DSH listener, trusted authority, automatic token bootstrap, session lifetime, TLS and credential confinement.

### Modified Capabilities

None. Requirements from changes 1–4 are re-verified on Ubuntu, not changed. `compose.yaml` gains a fixed `net-egress` subnet and a configurable secrets directory, and neither alters any spec behaviour.

## Impact

- New: `scripts/backup.sh`, `scripts/restore.sh`, `scripts/tls.sh`, `docs/host-inventory.md`, `docs/operations.md`, `docs/credentials.md`, `docs/upgrade-rollback.md`, `docs/security-validation.md`.
- New services and files:
  - `traefik` (reverse proxy, published 443), `oauth2-proxy` (Keycloak OIDC gate);
  - `token-gate` (launch-token bootstrap, DSH image + shared `dsh-run` volume);
  - `proxy/` Traefik static and dynamic configuration.
- `compose.yaml`: `SECRETS_DIR` (default `./secrets`), a fixed `net-egress` subnet, a `net-proxy` internal network with static addresses, no published DSH port, `DSH_HOST_ADDRESS` on `net-proxy`, `--public-url`/`--trusted-host`, and a shared `dsh-run` volume for the launch token.
- New credentials: Keycloak OIDC client id/secret and TLS material (public certificate + key, internal certificate for the proxy-to-DSH leg).
- Changes on the Ubuntu host:
  - Docker Engine/Compose installed or verified;
  - `ufw` rules for port 1234;
  - the `/opt/dsh` tree.
- The existing host DSH is backed up and left untouched. Importing its sessions is out of scope.
