---
tags: [guide, security, ssh, ufw, fail2ban, gitleaks]
---
# Security tools: SSH, ufw, fail2ban, gitleaks

## SSH
- Every guest has one admin account, `administrator`.
- Login is key-only. Each Role has its own key. The path is in `connection.yml`.
- ufw applies a `limit` rule to the SSH port. `baseline_ssh_from` restricts SSH to a LAN range for a group.
- Never put a private key in the repository, in the vault or in a chat.

## ufw (host firewall)
- Default: deny incoming, allow outgoing.
- Rules come from `baseline_ufw_rules` in `group_vars` or `host_vars`. Fields: `port`, `proto`, `rule`, `from_ip`, `comment`.
- A `host_vars` list **replaces** the group list for that host.
- The role only adds rules. Remove one by hand:
  ```sh
  sudo ufw status numbered
  sudo ufw --force delete allow from <cidr> to any port <port> proto tcp
  ```

## fail2ban
Bans addresses after repeated failed SSH logins. Defaults: 5 tries, 10 minutes window, 1 hour ban.
```sh
sudo fail2ban-client status sshd
sudo fail2ban-client set sshd unbanip <address>
```

## unattended-upgrades
Installs security updates by itself. Check: `sudo unattended-upgrade --dry-run -d`.

## gitleaks (secret scanner)
- Enable the hooks once per clone: `git config core.hooksPath .githooks`. Install with `brew install gitleaks`.
- `pre-commit` scans staged changes. `commit-msg` scans the message. CI scans the whole history (`.github/workflows/gitleaks.yml`).
- Rules: `.gitleaks.toml` (public). Private extra rules sit in `docs/private/gitleaks.private.toml`.
- Scan history: `gitleaks git --redact --no-banner --config .gitleaks.toml`.
- Scan text before you post it outside git: `scripts/scan-text.sh FILE`.
- **`gitleaks dir .` also scans gitignored private files.** Hundreds of findings there are expected. Use `gitleaks git` for a clean answer.

## Where secrets go
See [[Guide-Start-Here]], section "Where the private things are". Policy: [[security]]. Rotate a credential after any suspected exposure, including the Proxmox API token after imports.
