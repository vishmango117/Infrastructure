# DSH stack on the ai-sandbox guest

The DSH multi-sandbox stack runs on a cloud-init guest created by the `ai-sandbox-01` Stack.
It uses **rootful Podman** with the Docker Compose v2 provider, not the `compose_services`
Docker layer, because that is the runtime the stack was verified on.

## Layout

| Path | Contents |
|---|---|
| `/opt/dsh/app` | checkout of `services/aisandbox01` at the deployed commit |
| `/opt/dsh/app/env/ubuntu-podman.env` | deployment environment (`0600`, rendered by Ansible) |
| `/opt/dsh/credentials` | `client-token`, `runner-token-sb1..sb5`, `sso-*` secrets (`0700`) |
| `/opt/dsh/backups` | pre-change dumps only |

`dsh-compose.service` (rootful, oneshot, `RemainAfterExit`) starts the project after boot.
A deliberate stop is `sudo systemctl disable --now dsh-compose`; a plain `stop` is undone by the
next boot because the unit stays enabled.

## Deploy

```sh
cd terraform/homelab/stacks/ai-sandbox-01
terraform init && terraform apply

cd ../../../..
python3 ansible/inventory/generate.py
cd ansible
ansible-playbook playbooks/site.yml --limit ai_sandbox_01 --diff
```

The role installs Podman and the Compose provider, copies the tree, generates every missing
secret (existing values are kept), renders the environment file, builds the images and starts
the unit. The imported `aisandbox01` guest is excluded by a play condition until it is retired.

## Verify

```sh
sudo podman compose --env-file env/ubuntu-podman.env -f compose.yaml -f compose.sso-dev.yaml ps
sudo env HOST=ubuntu COMPOSE="podman compose" ENV_FILE=env/ubuntu-podman.env \
  SECRETS_DIR=/opt/dsh/credentials .venv/bin/python -m pytest tests/foundation tests/manager tests/sso
```

Then open `http://<guest-address>:8443/` from the LAN and sign in with the generated realm
account (`sso-operator-password`). The DSH listener itself is never published.

## Upgrade and rollback

1. Update the controller checkout to the target commit and re-run the role (or the `rsync`
   task alone), which rebuilds the images.
2. `sudo systemctl restart dsh-compose`.
3. Rollback is the same procedure at the previous commit; volumes and `/opt/dsh/credentials`
   are untouched, so sessions and secrets survive.

## Secrets

| Secret | Location | Read by |
|---|---|---|
| Stack tokens | `/opt/dsh/credentials/{client,runner-token-sb*}` | manager, runners |
| Keycloak admin password | `sso-admin-password` | operator, rendered into the env file |
| Realm user password | `sso-operator-password` | operator |
| OIDC client secret | `sso-client-secret` | oauth2-proxy, Keycloak |
| oauth2-proxy cookie secret | `sso-cookie-secret` | oauth2-proxy |

None of these is committed; the guest generates them once and keeps them across redeploys.

## Host isolation details

- Baseline's SSH rule is scoped to the LAN for this Role (`baseline_ssh_from`), because sandboxes share the
  Podman bridge and would otherwise reach host sshd at the gateway.
- UFW allows DNS from `198.18.0.0/15`, forwards from that range for Squid's egress, and route rules from the
  LAN to the published container ports; see the gotchas above.

## Known limits

- Plain HTTP and Keycloak `start-dev`: LAN-internal only. TLS and an internal CA are a later change.
- The `lmstudio` route needs `INFERENCE_HOST` reachable from the guest; without it the stack runs
  but model calls fail.
- SB5 reaches strata through a host forwarder that does not exist on this guest; the route stays
  idle until one is provided.

## Deployment gotchas found on the first rollout

- **Pinned digests must be multi-arch index digests.** The oauth2-proxy digest taken from an arm64 host
  produced `Exec format error` on the amd64 guest. Resolve the index digest from the registry
  (`Docker-Content-Digest` with the index media type) before pinning.
- **The cookie secret is a raw string, not base64.** oauth2-proxy accepts exactly 16, 24 or 32 bytes;
  a base64 value of 32 bytes is 44 characters and is rejected. Generate 32 hex characters.
- **AppArmor denies signals inside the sandboxes on Ubuntu.** `containers-default` blocks signaling crun, so
  task cancellation and the pid-limit test fail. The sandboxes run with `apparmor=unconfined`; NNP, cap_drop
  and seccomp are unchanged.
- **LM Studio must bind beyond loopback.** `llmster` serves on `127.0.0.1` by default; run
  `lms server start --bind 0.0.0.0` (or enable "Serve on Local Network") so the guest can reach
  `INFERENCE_HOST:1234`.
- **UFW blocks container egress and forwarded ports.** The host's `deny (routed)` default also drops
  Squid's own upstream connections, so every sandbox request hangs. Allow forwarding from `198.18.0.0/15`,
  and add the DNS/route rules from the entry above.
- **Container DNS needs UDP 53.** Allow both `53/udp` and `53/tcp` from `198.18.0.0/15`; with only TCP the
  lookups time out.
- **UFW blocks container DNS and forwarded ports.** Allow `53` (udp/tcp) from `198.18.0.0/15` so
  aardvark-dns answers service names, and add `ufw route` rules for the published container ports
  (`4180`, `8080`) from the LAN; otherwise the SSO entry times out.
- **Use `rsync --checksum`.** The overlay digest change kept the file size identical, so a mtime-based
  sync skipped it and the old image stayed in use.
- **`systemctl start` is a no-op on an active oneshot unit.** A changed Compose file is picked up only by a
  restart; the role's handler does that when the tree or environment file changes.
