# Design

## Context

See `proposal.md - Why`. What this change builds on and works around:

- Image references in the repository's Compose templates fall into three groups (read 2026-12-15): pinned by digest (Keycloak, oauth2-proxy, Immich Postgres, Valkey, Postgres, Squid, Tailscale), pinned by a tag variable (Traefik, Rakazo `v0.16.0`, Hermes, AdGuard with an empty default), and floating (Jellyfin, Grafana, Calibre-Web, cAdvisor, Immich server and ML on `release`, RustDesk, Minecraft, Satisfactory, local DSH builds).
- Compose projects are deployed by `compose_services` and by three service roles with their own templates: `dsh_stack`, `rakazo` and `hermes_agent`.
- `homelab-alerting-responder` gives incidents, reports, the owner channel and the read-only `observer` account. The responder's location and the channel are decided there.
- The agent already reaches the controller (`ssh azuredragon`) and runs Ansible from `~/Projects/Infrastructure/ansible`. Live VMs need `-e live_apply=true` for real runs.
- PBS backs up guests to an S3 datastore; restores are whole-guest or file-level, documented in the vault's `Architecture/PBS-Backup-and-Restore.md`.

## Goals / Non-Goals

**Goals:**
- A plan the owner can approve in one read, with an exact back-out.
- Execution that can only do what was approved.
- No rollback that silently loses or corrupts data.

**Non-Goals:**
- Auto-approval for any class or tier.
- Pinning images in the repository (owner decision per service).
- Agent-executed database restores or PBS restores.

## Decisions

**1. Digest capture as a shared task file.**
A task file `compose_services/tasks/record_digests.yml` runs `docker compose images --format json` and `docker inspect --format '{{.Image}}'` per container before and after the deploy and writes `ansible/inventory/deployments/<host>/<project>/<timestamp>.yml` on the controller (`delegate_to: localhost`), keeping the last 10. `dsh_stack`, `rakazo` and `hermes_agent` include the same file. Alternative: rely on `docker image ls` history on the guest. Rejected: prune and pull remove it, and it is not on the controller where plans are made.

**2. Pinned redeploy through a variable, only in `compose_services` at first.**
`compose_services_image_pins` maps `<project>.<service>` to an `image@sha256:<digest>` reference. The templates use `{{ pins[project ~ '.' ~ service] | default('<current reference>') }}`. Without pins the rendered file is unchanged (a test compares renders). The three service roles get the same mechanism in a later change; until then their plans offer restarts or role re-runs only. Alternative: edit the Compose file on the guest. Rejected: drift that the next run reverts without anyone noticing.

**3. Fixed action playbook `remediate.yml`.**
The agent does not compose arbitrary commands. `ansible/playbooks/remediate.yml` takes `plan_id`, `action` and a target, and supports only: `restart_container`, `restart_project`, `redeploy_pinned` (with a record id), and `rerun_role`. It refuses without `plan_id`, logs the plan id into the run output and the deployment record, and requires `live_apply` for Live VMs as other plays do. Plans for anything else (database restore, PBS restore, node or network work) list owner steps. Alternative: let the agent run shell over SSH. Rejected: approval could not be tied to what actually ran.

**4. Class assignment (initial).**

| Class | Services |
|---|---|
| `stateless` | Traefik on each host, cAdvisor, blackbox, oauth2-proxy, RustDesk, Squid |
| `stateful` | Jellyfin, Calibre-Web, Grafana, Minecraft, Satisfactory, Hermes agent |
| `stateful-db` | Immich, Keycloak (DSH), Meridian, Rakazo, Prometheus (time-series store) |
| `infrastructure` | Proxmox nodes, NAS, PBS, DNS resolvers (AdGuard), controller, bastion, `monitoring-01` |

AdGuard is `infrastructure`, not `stateful`, because it is a redundant pair and DNS is tier 1. Grafana is `stateful` because its dashboards come from files; only users and preferences live in its database.

**5. Plans and approvals live in the owner channel and the vault.**
Plan ids are `RP-<yyyymmdd>-<nn>`. The agent sends the plan in the owner channel chosen in `homelab-alerting-responder` (or the Hermes desktop session if the owner is there) and keeps it in the Hermes profile state. Approval is a reply containing `approve RP-...`; `reject RP-...` closes it. The agent checks the plan id and that the plan text is unchanged (hash) before executing. Every step is logged to `Deployed/Status-Log.md`.

**6. Database-backed services: forward fix first, restore as owner steps.**
For `stateful-db`, the plan's first option is a forward fix (configuration, restart, waiting for a migration to finish). If a rollback is needed, the plan lists: stop the project, restore the database from a named PBS snapshot or dump taken before the upgrade, redeploy pinned to the matching digest. The restore steps are owner steps; the agent executes only the stop and the pinned redeploy, and only after the owner confirms the restore is done.

**7. Drift and permanent fixes.**
A pinned redeploy leaves the guest different from the repository. The agent records drift in the Status-Log, opens a Backlog item on the Homelab Infrastructure board (org `mangolabsco`, project 6) and, if asked, writes a proposal under the vault's `Proposals/` with the repository fix. It does not write into the repository.

### Decision record (from the exploration with the owner)

| # | Question | Options | Owner answer | Result |
|---|---|---|---|---|
| 1 | What can the agent do without asking? | Restart class A and B automatically; always ask | Ask with a plan if required; never automatic; depends on criticality, some services can live without, DNS is critical | No auto-actions; tier sets urgency (spec), class sets limits (decision 4) |
| 2 | Patch or roll back? | Either, per service | Patch or rollback depending on the service | Class rules (decision 6), pinned redeploys (decision 2) |

## Risks / Trade-offs

- **[A plan waits while a tier 1 service is down]** → Accepted by the owner's rule. The plan is sent with the report so approval can be immediate.
- **[Approval spoofing in a shared channel]** → Only the owner's account in the chosen channel counts; the plan hash check stops a changed plan running under an old approval.
- **[Digest gone from the registry]** → A recorded digest may be deleted upstream. The plan step checks `docker manifest inspect` (or the local image) before proposing it, and says so if it cannot be pulled.
- **[Service roles without pins]** → DSH, Rakazo and Hermes rollbacks are limited to restarts and role re-runs until their roles adopt pins.
- **[Agent access through the controller is broad]** → `remediate.yml` limits actions, but the agent's SSH to the controller can run any playbook. The skill only runs `remediate.yml` with a plan id; a dedicated controller account restricted to that playbook is a possible follow-up.

## Migration Plan

1. Add digest capture; run every project's deploy once to create the first records.
2. Recreate the throwaway `cs-test` guest from its Stack (it is not in Proxmox today). Add pins with the render-equality test; try a pinned redeploy on `cs_test`.
3. Add `class` to the catalog and its validation.
4. Add `remediate.yml`; test each action on `cs_test`.
5. Extend the Hermes skill; run a drill on `cs_test` with an approved plan, a rejected plan and a changed plan.
6. Rollback: remove `remediate.yml` and the skill's plan section; records and pins are inert without them.
