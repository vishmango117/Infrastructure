---
tags: [guide, nas, truenas, smb]
---
# NAS and media mounts

## What it is
The NAS is a TrueNAS virtual machine. It serves SMB file shares. It holds media, photos and the manual backups.

## State today
- The NAS has its own change and runbook. This repository does not manage it with Terraform.
- The planned work: migrate TrueNAS CORE to SCALE and fix the OS type.
- It is the single copy of the manual backups. Losing it loses those backups. See [[Backup-and-Recovery]].

## How guests use it
- Role `media_mounts` mounts shares under `/mnt/media`.
- Shares used: `Movies`, `TV`, `Photos`.
- A shared group (`sharedmedia`, gid 1001) lets the services read files.
- Only `coreservices` and `cs-test` mount media.
- Server, username and password are in `private.yml`: `media_mounts_server`, `media_mounts_username`, `media_mounts_password`.
- The role refuses to mount until the username and password exist. Create a read-only NAS user for it.

## Everyday commands (on a media guest)
```sh
mount | grep /mnt/media
ls /mnt/media/Movies | head
sudo systemctl daemon-reload && sudo mount -a
```

## Gotchas
- Rebuild order: the NAS comes before `coreservices`. See [[recovery-runbook]].
- A mount that hangs usually means the NAS is down or its address changed.
