---
tags: [guide, podman]
---
# Podman

## What it is
Podman runs containers like Docker, without a background service. Rootful mode runs them as `root`.

## How it is used here
Only `ai-sandbox-01` uses Podman. The DSH stack was verified on Podman, so it stays on Podman. The Compose provider is Docker Compose v2, called as `podman compose`.

## Layout on the guest
| Path | Holds |
|---|---|
| `/opt/dsh/app` | The stack's source tree |
| `/opt/dsh/app/env/ubuntu-podman.env` | Environment file, mode 0600 |
| `/opt/dsh/credentials` | Generated secrets, directory mode 0700 |
| `dsh-compose.service` | systemd unit that starts the stack at boot |

## Everyday commands (on `ai-sandbox-01`)
```sh
sudo podman ps
sudo podman compose --env-file /opt/dsh/app/env/ubuntu-podman.env \
  -f /opt/dsh/app/compose.yaml -f /opt/dsh/app/compose.sso-dev.yaml ps
sudo podman logs --tail 100 <container>
sudo systemctl restart dsh-compose        # pick up a changed compose file
sudo systemctl disable --now dsh-compose  # deliberate stop (a plain stop is undone at boot)
sudo podman network ls
```

## Gotchas found here
- `systemctl start` does nothing on an active one-shot unit. Use `restart`.
- ufw blocks forwarded container ports and container DNS. The role adds `ufw route` rules and DNS rules. Do not remove them.
- Pin image digests that are **multi-arch index digests**. A single-arch digest gave `Exec format error`.
- Use `rsync --checksum` when you copy the tree. A changed file with the same size was skipped.
- AppArmor `containers-default` blocks signals in the sandboxes, so they run with `apparmor=unconfined`.

Full list: [[dsh-stack]], [[Guide-DSH]].
