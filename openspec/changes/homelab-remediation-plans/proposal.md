# Proposal

## Why

With `homelab-alerting-responder` in place, Hermes can explain an incident but not fix it. The owner wants the agent to go one step further, patch or roll back depending on the service, but never on its own: the agent proposes a plan, the owner approves it, and only then does the agent carry it out. How careful the plan must be depends on the service's criticality and on whether rolling back an image would also roll back data.

Two gaps block useful plans today. First, many services run floating image tags (`latest`, `release` or none: Jellyfin, Grafana, Calibre-Web, cAdvisor, Immich, RustDesk, the game servers, the local DSH builds), and AdGuard's tag variable defaults to empty, so nothing records which version ran before a change and a rollback plan cannot name a target. Second, services differ in what a rollback means: an image downgrade is safe for a stateless proxy but can corrupt a database that a newer release has already migrated.

## What Changes

- Record the exact image digest of every container before and after each Compose deploy, on the controller, kept per host and project.
- Let `compose_services` deploy a project with images pinned to a recorded digest, so a rollback is an Ansible run with a pin, not a hand edit on a guest.
- Add a `class` field to the service catalog: `stateless`, `stateful`, `stateful-db` or `infrastructure`.
- Define the remediation plan: what it must contain, the rules each class imposes, and its approval, execution, verification and record.
- Extend the Hermes responder skill: from an incident it can draft a plan, send it for approval, carry out an approved plan through the controller, verify with the health check and record the outcome.

No **BREAKING** changes. Images stay on their current tags; this change records them, it does not pin them.

## Capabilities

### New Capabilities
- `homelab/deployment-version-record`: per-deploy image digest records and pinned redeploys from a record.
- `homelab/remediation-plans`: plan content, class rules, owner approval, execution only of approved steps, verification and the record of every plan.

### Modified Capabilities
None. The foundation's catalog gains a field through this change's own requirement; the foundation's capability is not archived yet.

## Impact

- Depends on `homelab-monitoring-foundation` (catalog, health checks) and `homelab-alerting-responder` (incidents, owner channel, observer account).
- Changed files: `ansible/roles/compose_services/` (pre and post deploy digest capture, pin override), `ansible/inventory/group_vars/monitoring/services.yml` (`class`), `ansible/playbooks/` (a `remediate.yml` playbook with a fixed set of actions), `docs/ansible.md`, `docs/operations-runbook.md`, `docs/recovery-runbook.md`, `docs/hermes-agent.md`.
- Outside the repository: the Hermes responder skill gains plan drafting and execution; the controller gains a gitignored `ansible/inventory/deployments/` directory.
- The agent executes only through the controller's Ansible with an approved plan id. It gains no new standing access beyond what it already has on the controller.

## Out of scope

1. Any action without owner approval, at any tier.
2. Pinning every image to a fixed version in the repository; that is a separate owner decision per service.
3. Automated database rollback. Plans for `stateful-db` services name a PBS restore or a database dump restore as steps for the owner to approve, executed as documented in the recovery runbook.
4. Changes to Proxmox nodes, the NAS or the network made by the agent. Plans for `infrastructure` services describe owner steps only.
5. Writing fixes into the repository without the owner's request; permanent fixes are proposed in the vault under `Proposals/`.
