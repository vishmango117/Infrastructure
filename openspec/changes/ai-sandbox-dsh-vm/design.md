# Design

## Context

See `proposal.md - Why`. The relevant current state:

- `terraform/homelab/stacks/ai-sandbox` manages one hand-built guest through `vm-legacy` (imported, no cloud-init, no agent, `on_boot = false`). Swapping the module in place would make `terraform apply` destroy that guest, which the change must avoid.
- `vm-cloudinit` clones the Golden image on the same node and takes `admin_user`, `ssh_public_keys`, `ipv4_address`, `ipv4_gateway`, `dns_servers`, `admin_user`, sizing and the node's template ID as inputs. Committed Stacks carry `.example` values only.
- `ansible/inventory/generate.py` maps the Role `ai-sandbox` to the group `ai_sandbox`; per-group SSH user and key live in gitignored `connection.yml`, admin public keys in `group_vars/all/private.yml`.
- `compose_services` installs Docker and deploys templates from `/srv/services`; the DSH stack is a separate tree (`services/aisandbox01`) with its own Compose files, `gen-secrets.sh`, env examples and acceptance suites, verified on Podman.
- No spec exists under this root yet; `homelab-terraform-rebuild` (in flight) defines the module/Ansible layers this change follows.

## Goals / Non-Goals

**Goals:**
- A replacement `ai-sandbox` guest created from code, with fresh keys and secrets.
- The verified DSH stack running on it under Podman, surviving reboot, with the same Compose files.
- Evidence from the stack's own suites and a browser SSO login before anything is declared done.

**Non-Goals:**
- DNS integration (`<internal-domain>`), TLS/public exposure, or a production-grade SSO (the overlay remains the dev-mode harness, LAN-only).
- Migrating data from the current guest; it is auxiliary and has no production data.
- Changing any other Role, the Docker-based `compose_services` layer, or the service's own `add-ubuntu-production-deployment` change.
- Retiring the old guest in this change's apply: that is a separate, approved step.

## Decisions

### D1. New Stack, not an in-place module swap
Create `terraform/homelab/stacks/ai-sandbox-01` using `vm-cloudinit` and leave the `ai-sandbox` Stack untouched. Swapping modules in place would destroy the imported guest during the same apply that creates the replacement; a second Stack makes "create, verify, then retire" physically possible.

### D2. Sizing is explicit
The stack's own limits sum to roughly 11 GB (five sandboxes, manager, DSH, Keycloak, proxy, gate, squid). The guest gets **8 cores, 16 GB, 64 GB disk** set explicitly rather than via a Profile, following the `cs-test` precedent. `on_boot = true`; agent enabled; NIC firewall off (matches cloud-init guests).

### D3. Identity and keys
- Guest name `ai-sandbox-01`, same Role tag so `generate.py` files it under `ai_sandbox`.
- A new ed25519 keypair per Role is generated on the controller; the private half stays under the controller's key store and is referenced from `connection.yml`, the public half is added to the Role's admin keys in `private.yml` and installed by cloud-init.
- Host keys are verified through the Proxmox console before `known_hosts` is updated; password authentication is never enabled.
- The guest's IPv4, gateway, DNS, MAC, VM ID and template ID come from gitignored `terraform.tfvars`; committed files keep `.example` placeholders.

### D4. Podman, rootful, with the Docker Compose v2 provider
The stack was verified with `podman compose` driving Docker Compose v2; the same provider is installed on the guest so `!reset`/`!override`, `mem_limit`, `pids_limit`, secrets and healthchecks behave identically. Podman runs **rootful** under a systemd-managed project for parity with the verified runtime and to avoid unverified rootless cgroup/network behaviour. This is a deliberate divergence from the estate's Docker-based `compose_services` layer, so the deployment gets a purpose-built Ansible role instead of that shared one.

### D5. Filesystem and secrets layout
```
/opt/dsh/app/          checkout of services/aisandbox01 at a pinned commit (administrator)
/opt/dsh/app/env/      ubuntu-podman.env (0600): SSO_HOST, SSO_BIND, INFERENCE_HOST, STRATA_*
/opt/dsh/credentials/  0700 administrator: client-token, runner-token-sb1..5,
                       sso-admin-password, sso-operator-password,
                       sso-client-secret, sso-cookie-secret
/opt/dsh/backups/      0700: pre-change dumps only
```
`gen-secrets.sh` remains the only generator for stack tokens and is idempotent; the SSO values are generated once with `openssl rand`, written to the credentials directory, and injected into the environment and the rendered Keycloak realm. Nothing generated is committed; images receive no secret.

### D6. Deployment and boot persistence
One Ansible role (`dsh_stack`) installs `podman`, `docker-compose-v2`, `git`; creates the layout; copies the tree from the controller's pinned checkout; runs the secret generation; builds the images; starts the project with `podman compose --env-file ... up -d`; and installs `dsh-compose.service` (rootful, oneshot, `RemainAfterExit=yes`, `After=network-online.target`, `WorkingDirectory=/opt/dsh/app`) that starts the project on boot. A deliberate stop is `systemctl disable --now dsh-compose` — a plain `stop` is not enough, because the unit is enabled. Rollback and upgrade are the same mechanism at a different commit.

### D7. Exposure
`SSO_HOST` and `SSO_BIND` are the guest's LAN address; the SSO entry listens there only, and the guest firewall allows 8443/18081 from the LAN CIDR. DSH keeps no host port. The overlay's Keycloak stays in `start-dev` and HTTP: acceptable for a LAN-internal deployment, not for public exposure. TLS, an internal CA and a `<internal-domain>` record are explicitly a later change.

### D8. Verification is the definition of done
Rollout success requires, on the guest: `podman compose ps` showing every service healthy; the stack's `tests/foundation`, `tests/manager` and `tests/sso` suites passing with `HOST=ubuntu COMPOSE="podman compose" ENV_FILE=env/ubuntu-podman.env`; a browser SSO login from the LAN; a reboot proving the unit restores the stack; no published DSH port; and the old guest still present and unchanged.

## Risks / Trade-offs

- **Podman on Ubuntu is unproven for this stack.** The local host was macOS/Podman; amd64 image builds and Compose v2 feature support on Ubuntu are untested. First task is a throwaway smoke on the guest; a failure stops the rollout rather than silently switching runtime.
- **Rootful Podman is root-equivalent.** Access to the guest is key-only and limited to the admin account; rootless is future work.
- **The SSO overlay is a dev harness.** Generated credentials and LAN binding reduce, but do not remove, the risk; it is not a production identity deployment.
- **No DNS name.** Users reach the UI by IP until the internal-DNS change lands.
- **INFERENCE_HOST must be reachable from the guest.** Without it DSH starts but model calls fail; the value is a private-variable decision and is verified from the guest.
- **Retiring the old guest is irreversible.** It waits for the verification evidence plus approval, and a backup is taken first.
- **Two Stacks for one Role during the transition.** The inventory briefly lists both; retirement removes the old entry.

## Migration Plan

1. Back up the current guest (vzdump) and record its live values.
2. Add the new Stack with private tfvars; `terraform plan` shows exactly one guest to add.
3. Apply; Baseline; verify SSH and host keys through the console.
4. Run the installation role; build; start; verify (D8).
5. With approval: power off the old guest, leave it stopped for a short observation window, then destroy its Stack and update `docs/proxmox-inventory.md`.
6. Record the new guest in the private Masterlist.

## Open Questions

- Which LM Studio host and port should `INFERENCE_HOST` name for the guest?
- Is the SSO overlay required on this guest, or is the base stack sufficient for the first deployment? (Assumed required: "the entire stack".)
- Rootful Podman accepted for now? (Assumed yes, for parity; rootless is a follow-up.)

## Rollout notes (from the first deployment)

- The Stack directory is `ai-sandbox-01`; `generate.py` maps it to the `ai_sandbox` group and the generated
  inventory names the host `ai_sandbox_01`. The play excludes the imported `aisandbox01` guest by name until
  retirement.
- Image digests must be multi-arch **index** digests: the arm64 oauth2-proxy digest caused `Exec format error`
  on the amd64 guest.
- oauth2-proxy needs a raw 16/24/32-byte cookie secret (32 hex characters), not base64.
- UFW's routed default blocks both Squid's upstream traffic and DNAT'd container ports; the role allows
  forwarding from `198.18.0.0/15`, DNS (udp/tcp 53) from that range, and route rules for the published
  container ports from the LAN.
- The role syncs with `rsync --checksum`; a same-size file (an image digest change) is otherwise skipped.
- A changed Compose file requires a restart of the oneshot unit; the role's handler does that, because
  `systemctl start` on an active oneshot is a no-op.
