# Tasks

## 1. Preconditions and backup

- [x] 1.1 Confirm the controller can run Ansible for the `ai_sandbox` group and that the Golden image template exists on the target node; record the template VM ID. Verify `ansible-inventory --graph` lists `ai_sandbox` and the template ID resolves on that node.
- [x] 1.2 Take a `vzdump` backup of the current `ai-sandbox` guest and record its live values (VM ID, MAC, address). Verify the dump and its config file exist before touching Terraform.

## 2. Terraform: the replacement guest

- [x] 2.1 Add `terraform/homelab/stacks/ai-sandbox-01` using `vm-cloudinit`, with `variables.tf`, `providers.tf`, `versions.tf` and `terraform.tfvars.example`. Put the VM ID, MAC, IPv4, gateway, DNS and template ID in gitignored `terraform.tfvars`. Verify `terraform init -backend=false` and `terraform validate` succeed.
- [x] 2.2 Run `terraform plan` in the new Stack. Verify it proposes exactly one cloud-init guest to add and no change to the existing `ai-sandbox` Stack.
- [x] 2.3 Apply the plan. Verify the guest boots, cloud-init completes, the guest agent reports the address and hostname, and SSH with the Role key works.

## 3. Keys and host identity

- [x] 3.1 Generate a new ed25519 keypair for the Role on the controller, store the private half in the controller key store, add the public half to the Role's admin keys in `group_vars/all/private.yml`, and reference it from `connection.yml`. Verify `ssh -i <role-key> administrator@<guest-ip> true`.
- [x] 3.2 Read the guest's SSH host key fingerprint from the Proxmox console, compare it with `ssh-keyscan`, then update `known_hosts`. Verify password authentication is refused.

## 4. Installation role

- [x] 4.1 Create the `dsh_stack` Ansible role and attach it to the `ai_sandbox` group in the site playbook. Install `podman`, `docker-compose-v2` and `git` at pinned versions. Verify `podman --version` and `docker compose version` (must be v2.24 or newer for `!reset`/`!override`).
- [x] 4.2 Create `/opt/dsh/{app,credentials,backups}` with the design's owners and modes. Verify with `stat` that `credentials` and `backups` are `0700`.
- [x] 4.3 Copy the pinned `services/aisandbox01` checkout to `/opt/dsh/app` (excluding `.venv`, `secrets/`, `env/*.env` and test caches). Verify the file list and that no secret material was copied.
- [x] 4.4 Run `scripts/gen-secrets.sh` with `SECRETS_DIR=/opt/dsh/credentials`. Verify `client-token` and `runner-token-sb1..sb5` exist with owner-only readable content, and that re-running the role keeps them unchanged.
- [x] 4.5 Generate the SSO credentials once (Keycloak admin password, realm user password, client secret, oauth2-proxy cookie secret) into the credentials directory, and render `/opt/dsh/app/env/ubuntu-podman.env` (`0600`) with `SSO_HOST`/`SSO_BIND` set to the guest's LAN address, `INFERENCE_HOST` from the private variables, and the generated values. Verify no generated value appears in the repository.
- [x] 4.6 Install and enable `dsh-compose.service` (rootful, oneshot, `RemainAfterExit=yes`, `After=network-online.target`, `WorkingDirectory=/opt/dsh/app`). Verify `systemctl is-enabled dsh-compose`.
- [x] 4.7 Build the images and start the project. Verify `podman compose ps` shows every expected service healthy; capture the output.

## 5. Verification

- [x] 5.1 On the guest, run `HOST=ubuntu COMPOSE="podman compose" ENV_FILE=env/ubuntu-podman.env pytest tests/foundation tests/manager`. Verify zero failures and record the counts.
- [x] 5.2 Run `pytest tests/sso` under the same environment. Verify zero failures.
- [x] 5.3 From a LAN client, open the SSO entry point, sign in with the generated realm account, and verify the DSH interface loads with no token handling.
- [x] 5.4 Reboot the guest and verify the stack returns. Then `systemctl disable --now dsh-compose`, reboot, and verify it stays down; re-enable it and verify recovery.
- [x] 5.5 Verify exposure: `podman port` shows no DSH port, `8443`/`18081` answer on the LAN address only, and the host firewall allows just the LAN CIDR.
- [x] 5.6 Verify the pre-existing `ai-sandbox` guest is still present with its original VM ID, MAC and address.

## 6. Cutover and retirement (approval gated)

- [ ] 6.1 With explicit approval, power off the old guest and observe the replacement for the agreed window.
- [ ] 6.2 With explicit approval, destroy the old `ai-sandbox` Stack, remove its inventory entry and update `docs/proxmox-inventory.md`. Verify no Terraform state or inventory entry remains.
- [x] 6.3 Record the new guest in the private Masterlist.

## 7. Documentation

- [x] 7.1 Add a runbook section covering deploy, verify, upgrade, rollback, stop/disable and where each secret lives.
- [x] 7.2 Update `docs/ansible.md` and the `docs/proxmox-inventory.md` Role table. Verify links and that the Role's runtime divergence (Podman) is stated.
