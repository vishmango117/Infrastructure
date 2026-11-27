---
tags: [guide, obsidian, documentation]
---
# Obsidian vault

## What it is
Obsidian is a note app. A vault is a folder of Markdown files. Nothing else is needed.

## Where it is
The vault `AgenticVault` is a folder in Google Drive. The notes for this project are in `Projects/Infrastructure/`. Any tool that writes Markdown into that folder can add notes.

## Layout
| Folder | Written by |
|---|---|
| `00-Index.md` | By hand |
| `Architecture/`, `Codebase/`, `Decisions/` | By hand. **These exist only in the vault** |
| `Deployed/Known-Issues.md` | By hand |
| `Deployed/VM-List.md` | Generated. **Holds live addresses**: every guest with VM ID, local IP, Tailscale IP |
| `Deployed/DNS-Records.md` | Generated. **Holds live DNS addresses** from `dns_custom_records` |
| `Deployed/Current-Deployment.md` | Generated. **Holds live addresses and credentials** |
| `Reference/` | Generated: copy of `docs/*.md` |
| `Guides/` | Generated: copy of `docs/guides/*.md` |

## Refresh the generated parts
From the repository root on the operator machine:
```sh
OBSIDIAN_DIR="<vault>/Projects/Infrastructure" python3 scripts/obsidian-export.py
```
Run it on the home network or over Tailscale. The script stops without writing if Proxmox is unreachable. It reads Terraform state, the Proxmox API, the guest agents, the private Ansible files, `dns_custom_records` and `tailscale status`. It also reads three DSH secrets over SSH. It refuses to write inside the repository.

## Write notes
- Link notes with `[[Note Name]]`. Names must be unique across the vault.
- Draw diagrams with a ```` ```mermaid ```` block. Obsidian renders them.
- Put tags in the front matter: `tags: [infrastructure]`.

## Rules
- Only `VM-List` (addresses), `DNS-Records` (DNS addresses) and `Current-Deployment` (addresses, logins, tokens) may hold live values.
- Never copy any of them into the repository, a chat or an issue.
- Never record the contents of a private SSH key.

## Risks
- A `*` in the Tailscale column of `VM-List` means the address came from the tailnet device with the same name, because the guest agent did not answer. Treat it as likely, not proven.
- The hand-written notes have no copy in the repository. Use Google Drive version history, or move them into `docs/` if you want git history.
- The vault syncs to the cloud, and it contains live credentials. Protect the Google account with a second factor.
