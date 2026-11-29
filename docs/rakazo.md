# Rakazo

A Standard VM, `ai-sandbox-03`, that runs Rakazo for testing. Terraform creates the guest. Ansible installs Tailscale and deploys Rakazo from the published images as one Docker Compose project. You reach it from the LAN and from the tailnet. No public path exists.

## Inputs

Real values live in gitignored files. Committed files hold placeholders only.

- `terraform/homelab/stacks/ai-sandbox-03/terraform.tfvars`: Proxmox endpoint and token, node, VM ID, name, Golden image template ID, MAC, address, gateway, DNS, SSH keys.
- `ansible/inventory/host_vars/ai_sandbox_03.yml` (copy the `.example`): LAN address, tailnet HTTPS name, image tag, upstream ref, sign-up switch, firewall rule.
- `ansible/inventory/group_vars/all/private.yml`: `rakazo_postgres_password`, `rakazo_postgres_app_password`, `rakazo_better_auth_secret`, `rakazo_encryption_key`, `rakazo_screen_proxy_secret`, `rakazo_sandbox_supervisor_token`, `rakazo_signup_allowlist`, `tailscale_auth_key`.
- `ansible/inventory/connection.yml`: the `ai_sandbox` group SSH user and key.

Generate each Rakazo secret once with `openssl rand -hex 32`. Never change `rakazo_encryption_key` after the first start. Stored model credentials become unreadable.

## Before you start

1. In the Tailscale admin console, enable MagicDNS and HTTPS certificates.
2. Create a single-use auth key. Put it in `private.yml` as `tailscale_auth_key`.
3. Copy `host_vars/ai_sandbox_03.example.yml` to `ai_sandbox_03.yml` and fill it. The tailnet name is `ai-sandbox-03.<tailnet>.ts.net`.

## Create

1. Copy the Stack `terraform.tfvars.example` to `terraform.tfvars` and fill it.
2. Run `terraform init -backend=false`, `terraform validate` and `terraform plan` in `stacks/ai-sandbox-03`. The plan adds one guest (2 cores, 4096 MB, 32 GB) and changes nothing else.
3. Apply. Run the playbook from the controller while the apply waits for the guest agent, which Baseline installs.
4. Run `python3 ansible/inventory/generate.py`. The host `ai_sandbox_03` joins the `ai_sandbox` group. It is a Live VM for the guard, so real runs need `-e live_apply=true`.
5. Run `ansible-playbook playbooks/site.yml --limit ai_sandbox_03 -e live_apply=true --diff`.

## Configure

`site.yml` runs Baseline, Docker, Tailscale, then Rakazo for this host only.

- `tailscale` adds the vendor repository, joins the tailnet, and runs `tailscale serve --bg --https=443` to the LAN web address. It never uses Funnel.
- `rakazo` checks Docker Engine 26 or newer and checks the six secrets. It renders `/srv/services/rakazo/.env` (mode 0600) and copies the upstream Compose file. It installs the bot egress ruleset, then starts the project.

Origins:

| Setting | Value |
|---|---|
| `BETTER_AUTH_URL`, `WEB_ORIGIN`, `API_URL`, `RAKAZO_HOST` | The tailnet HTTPS name |
| `RAKAZO_EXTRA_AUTH_ORIGINS` | `http://<lan-address>:5173` |
| `RAKAZO_ALLOWED_HOSTS` | The LAN address and the tailnet name |
| `RAKAZO_WEB_BIND` | The LAN address, never `0.0.0.0` |

Docker-published ports bypass `ufw`. The LAN address bind is the control. The `ufw` rule for 5173 is a second layer.

`host_vars` also allows the tailnet range `100.64.0.0/10` on ports 22 and 5173 (see `host_vars/ai_sandbox_03.example.yml`). The HTTPS name reaches Rakazo through `tailscale serve`, which connects to the LAN address from the guest itself.

The LAN origin uses plain HTTP, and a browser cannot sign in there. Rakazo sets its session cookie with the `Secure` flag (checked: `__Secure-better-auth.session_token; Secure`), and a browser drops that cookie on plain HTTP. The sign-in request succeeds, but the page never gets a session and the interface stays on "creating account" or the sign-in spinner. Use the tailnet HTTPS address on the LAN too. The LAN address is only good for a page check (`/health`).

## Verify

- `docker compose ps` in `/srv/services/rakazo` shows every service running.
- `ss -ltn` shows port 5173 on the LAN address only.
- From another LAN host, only SSH and 5173 answer.
- The tailnet HTTPS name loads the sign-in page with a valid certificate. Test from a device that is not on the LAN.
- Sign-in over the LAN address works and shows no `INVALID_ORIGIN` error.
- SSH over the tailnet address works with `ufw` on.
- `iptables -S DOCKER-USER` shows the `rakazo-c` drops. They remain after `ufw reload` and a reboot.
- A bot computer reaches a public site and cannot reach a LAN address.
- A second run of the playbook reports no changed task. The upstream file starts three one-shot containers (`computer`, `data-init`, `migrate`) on every run. The role does not count them as a change.
- After a reboot, the guest rejoins the tailnet, the service answers on both origins, and the egress drops are still present.

## Sign-up

Sign-up is controlled by `rakazo_signups_enabled` in `host_vars/ai_sandbox_03.yml`. The role default is `false`. On `ai-sandbox-03` it is `true` with an empty allowlist, so anyone who can reach the tailnet address or the LAN address can create an account on the **Sign up** page. Run the playbook after you change it.

- Registration needs no email. Do not set `rakazo_signup_allowlist`: a nonempty list makes Rakazo require email delivery (SMTP), and sign-up fails with "Registration requires email delivery". To limit who can register, configure SMTP first (`SMTP_URL`, `EMAIL_FROM`), then set an allowlist.
- Every account can run bot computers with a shell and a browser on this guest. The computers run in containers with restricted egress, but the supervisor holds the Docker socket. Open registration is acceptable only because the guest is reachable from the LAN and the tailnet only and holds no production data.
- To close registration, set `rakazo_signups_enabled: false` and run the playbook. The page then says "Registration is closed". Existing accounts keep working.
- To make an account without open registration, close sign-up and use the private owner setup:
```sh
ssh ai-sandbox-03
read -r -p "Account email: " OWNER_EMAIL
read -r -s -p "Account password (at least 16 characters): " OWNER_PASSWORD
export OWNER_EMAIL OWNER_PASSWORD
cd /srv/services/rakazo
sudo --preserve-env=OWNER_EMAIL,OWNER_PASSWORD docker compose exec -e OWNER_EMAIL -e OWNER_PASSWORD api node dist/cli/bootstrap-owner.js
unset OWNER_EMAIL OWNER_PASSWORD
```
- To remove an account: `sudo docker compose exec api node dist/cli/admin.js account delete <email> --confirm` (leave out `--confirm` to preview). This deletes the account and its workspace.
- Email recovery of a forgotten password does not work without SMTP.

## Local models

Rakazo refuses a model endpoint on a private address (LAN, loopback, `.local`) with the message "Private model endpoints need MCP_ALLOW_PRIVATE_ENDPOINT=true on the API and worker". `rakazo_allow_private_endpoints: true` in `host_vars/ai_sandbox_03.yml` sets that variable on both. The role default is `false`.

- The setting applies to every user, and it applies on save, on discovery and on every run. With open registration, anyone who registers can make the API connect to any LAN address. Close registration, or accept that risk.
- The API and the worker make the model calls. Bot computers do not, so their restricted egress does not matter here.
- The model server must listen on an address the guest can reach. LM Studio listens on loopback by default. Start it for the network (`lms server start --bind 0.0.0.0`) and check the macOS firewall.
- Use the LAN address or the tailnet address of the model machine: `http://<address>:<port>/v1`. A tailnet address works from the guest, because the guest is on the same tailnet.
- Check from the guest first: `ssh ai-sandbox-03 'timeout 4 bash -c "echo > /dev/tcp/<address>/<port>" && echo open'`.
- To fix one endpoint for all users without the open setting, use the upstream `RAKAZO_LOCAL_MODELS` and `RAKAZO_LOCAL_MODELS_URL` instead. They are not configured here.

## Shared folder for bots

`rakazo_computer_mounts` in `host_vars/ai_sandbox_03.yml` mounts host folders into every bot computer. On `ai-sandbox-03` it mounts `/home/administrator/Projects` at `/mnt/projects` inside each computer, **read-write**, so bots can run project builds there. The role default is an empty list.

- The format is `source:target`, or `source:target:rw` for write access. Targets must sit below `/mnt`, `/media` or `/srv`. Paths must be absolute.
- The setting is deployment-wide. Every bot in every Space sees every mount, and with `rw` any bot can change or delete what other bots read. With open registration, every registered user's bots can read this folder. Close registration, or keep secrets out of the folder.
- Read-only is the safer start: drop `:rw` from the entry. Read-write is set here. The bot user is uid 1000, the same as `administrator`, so it can write the folder and files it creates belong to `administrator`. The computer image has `git`, `node` and `python3`. Install any other build tool inside the computer.
- A bot with write access can change or delete any project in the folder. Keep a copy (a git remote) of anything you need.
- A computer that already exists keeps its old mounts. Restart or recreate the computer to get the new mount.
- Check on the guest: `sudo docker compose -f /srv/services/rakazo/compose.yml exec supervisor sh -c 'echo $SANDBOX_COMPUTER_MOUNTS'`.

## Egress

Bot computers start in restricted mode. They reach the public internet. They cannot reach the guest, the LAN, `100.64.0.0/10` or metadata addresses. They use the public resolvers in `rakazo_computer_dns`.

To let a bot reach a LAN service, set `rakazo_open_egress: true` and run the playbook. The role removes the host ruleset. This opens the LAN to agent code. Set it back to `false` when you finish.

## Upgrade

1. Archive the data (see Backup).
2. Fetch the three upstream files at the new ref into `roles/rakazo/files/`. Compare them with the old files.
3. Set `files/UPSTREAM_REF`, `rakazo_upstream_ref` and `rakazo_image_tag` to the new ref.
4. Run the playbook. The database volume, bot homes and audit log stay.

## Backup

Backup coverage belongs to the storage work. Before an upgrade or a reset, archive the Docker volumes of the `rakazo` project and `private.yml`. The encryption key is in `private.yml`. Without it, stored credentials cannot be read.

## Rollback and removal

1. Archive the volumes.
2. Remove the guest from the tailnet in the admin console.
3. Run `terraform destroy` in `stacks/ai-sandbox-03` only.

To delete only the Rakazo data on a running guest, set `rakazo_state: absent` and `rakazo_confirm_data_reset: true`. The role refuses without the second variable.

## Exposure

- No public port. No tunnel. No Funnel.
- The supervisor holds the Docker socket and bots run agent code. A bot escape owns this guest. Keep production data and real credentials off it.
