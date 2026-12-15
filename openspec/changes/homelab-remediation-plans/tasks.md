# Tasks

## 1. Deployment version records

- [ ] 1.1 Add `ansible/roles/compose_services/tasks/record_digests.yml` (before and after each project deploy, written on the controller under the gitignored `ansible/inventory/deployments/<host>/<project>/`, last 10 kept) and add `**/inventory/deployments/` to `.gitignore`. Verify `git check-ignore` lists a record path, a deploy of one project writes a record with before and after digests for every container, and the eleventh record removes the oldest.
- [ ] 1.2 Include the same task file in `dsh_stack`, `rakazo` and `hermes_agent`. Verify a check-mode run of each role still passes and a real run on one of them writes a record.
- [ ] 1.3 Scan all records with `gitleaks` and grep for `=` assignments from environment blocks. Verify nothing is found. Document records in `docs/ansible.md`.

## 2. Pinned redeploys

- [ ] 2.1 Recreate the throwaway `cs-test` guest from its Stack if it is still absent from Proxmox. Verify it runs and `site.yml --limit cs_test` reaches it.
- [ ] 2.2 Add `compose_services_image_pins` and use it in every `compose_services` project template. Add a render test that renders every template with no pins before and after the change and compares them. Verify the renders are byte-identical and `docker compose config` passes on each.
- [ ] 2.3 On `cs_test`, deploy a project, change its image, deploy again, then redeploy pinned to the first record. Verify the containers run the first digest, a new record shows the pin, and the daily digest code lists the project as pinned. Document pins and how to remove one in `docs/ansible.md` and `docs/recovery-runbook.md`.

## 3. Service classes

- [ ] 3.1 Add `class` to every entry in `ansible/inventory/group_vars/monitoring/services.yml` using design decision 4, and extend the catalog validation to fail on a missing or unknown class. Verify validation fails on a broken copy and passes on the real catalog.

## 4. Remediation playbook

- [ ] 4.1 Add `ansible/playbooks/remediate.yml` with `plan_id`, `action` (`restart_container`, `restart_project`, `redeploy_pinned`, `rerun_role`) and target, refusing without `plan_id`, refusing unknown actions, refusing `infrastructure`-class targets and `stateful-db` downgrades without `restore_confirmed=true`, honouring `live_apply`, and writing the plan id into the run output and deployment record. Verify `ansible-lint` passes and each refusal triggers in a check-mode test.
- [ ] 4.2 Exercise every action on `cs_test`. Verify each one changes only its target, the probe for the service returns up afterwards, and the plan id appears in the record. Document the playbook in `docs/operations-runbook.md`.

## 5. Hermes plan workflow

- [ ] 5.1 Extend the Hermes skill `homelab-incident-responder` with plan drafting (every field of the `remediation-plans` spec, class rules, pair check, digest availability check), plan ids, plan hashing, delivery by tier, and approval parsing (`approve RP-...`, `reject RP-...`) from the owner's account only. Verify a dry run produces a complete plan for a `stateless`, a `stateful-db` and an `infrastructure` incident, and the `stateful-db` plan names a backup and puts the restore in owner steps.
- [ ] 5.2 Add execution: on approval, check id and hash, run `remediate.yml` on the controller, read the probe, report, append the Status-Log, open a board item for drift. Verify the run refuses an unapproved id and a plan whose text changed after approval.
- [ ] 5.3 Drill on `cs_test` with the owner: one approved plan (restart), one rejected plan, one plan that needs an extra step mid-way (expect a new id and a stop), and one pinned rollback. Verify nothing ran without approval, the Status-Log has every plan and outcome, and the pinned rollback produced a drift entry and a Backlog item on project 6 in `mangolabsco`.

## 6. Documentation

- [ ] 6.1 Update `docs/operations-runbook.md` (approving a plan), `docs/recovery-runbook.md` (pinned rollback, database rollback with PBS), `docs/ansible.md` (records, pins, `remediate.yml`), `docs/hermes-agent.md` (plan workflow, approval syntax), `docs/security.md` (what the agent can execute and how it is limited) and `docs/monitoring.md` (catalog `class`). In the vault update `Decisions/Decision-Homelab-Monitoring.md` (this change's status and the owner's no-automatic-action rule), `Architecture/PBS-Backup-and-Restore.md` (restore steps used by plans) and `Infrastructure/Work-Tracking.md`. Verify no doc or note names a real address, VM ID or secret.

## Workflow follow-up

- Consider a follow-up change to add pins to `dsh_stack`, `rakazo` and `hermes_agent`, and a controller account limited to `remediate.yml`.
- Archive this change after the owner confirms the drill results, updating the Decision note first.
