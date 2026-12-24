# Operations Runbook

## Routine checks
- Review host and service health.
- Review backup job results and capacity thresholds.
- Review security updates and relevant alerts.
- Confirm monitoring and alert delivery are functioning. Open the Grafana Homelab Overview (`http://grafana.<domain>:3000`): tier 1 tiles green, nothing red, the DNS pair up, and no node near its memory or swap limit (see `docs/monitoring.md`). Grey tiles are guests that are off by design.

## Two-node cluster and quorum
- The cluster has two nodes, so quorum is 2 of 2. With one node down, the survivor refuses to create, start-from-API or migrate guests (`cluster not ready - no quorum?`) and its web UI is read-only for cluster state. Guests already running on the surviving node keep running.
- Check with `pvecm status` on a node: expect `Total votes: 2`, `Quorate: Yes`.
- Planned maintenance on one node: shut its guests down cleanly first; expect no guest creation, Terraform apply or migration until it returns.
- Emergency only, on the surviving node as root: `pvecm expected 1` restores writes. Undo by bringing the other node back; never run it while both nodes are up.
- Removing a node for good: copy its `/etc/pve/nodes/<node>` config first (it records each guest's MAC, disks and address), then `pvecm delnode <node>` from a node that has quorum. Update every Stack's `node_name` afterwards.
- Longer term, a third vote (a small QDevice on the controller or another always-on host) removes the single-point-of-failure; not set up yet.
- Disk capacity is uneven: the second node holds tens of GB free, the larger node hundreds. Place large guests on the larger node.

## Change procedure
1. Describe the change, impact, and rollback plan.
2. Verify backups or snapshots where appropriate.
3. Apply the change during an approved window.
4. Run health checks and validate expected behavior.
5. Record outcome and update relevant documentation.

## Growing a shared guest

`ai-sandbox-01` is a Live VM shared by the DSH stack and Hermes Agent. Its size (`cores`, `memory`, `disk_size`) comes from variables in the Stack's gitignored `terraform.tfvars`; the Hermes account also has its own systemd ceiling (`hermes_agent_memory_max`, default 3G).

Thresholds, measured on the guest (never estimated):
- **Memory:** available memory stays below 1.5 GiB in three checks at least one hour apart.
- **Disk:** root filesystem use exceeds 80 percent.
- **CPU:** 15-minute load average stays above the guest's vCPU count in three checks at least one hour apart.

Growth procedure:
1. Attach the three measurements (with timestamps) to the request.
2. On the operator machine run `python3 ~/.hermes/profiles/infrastructure/skills/devops/homelab-tailnet-access/scripts/pve_headroom.py` and record the node's free memory and swap in use. If the increase would leave under 1 GiB free on the node, stop and ask the owner what to free; apply nothing.
3. In the controller's Stack `terraform.tfvars` change only the one variable (`cores`, `memory` or `disk_size`).
4. Run a plan from a scratch copy of the tree, for example with `tf_run.py ai-sandbox-01 plan -detailed-exitcode`. The plan must show exactly one in-place update on this guest and no create or destroy. If the Stack's `pm_api_token` in tfvars is stale (HTTP 401), override it for the plan from the vault note rather than editing the file unless the owner asks.
5. If the plan reports a restart is needed, apply only in an owner-approved window: the guest runs DSH and Hermes.
6. Apply, then for a disk increase extend the root filesystem on the guest (`growpart` and `resize2fs`). Never shrink the disk.
7. Verify with a second `plan -detailed-exitcode` (exit 0), and `free -m` / `df -h /` on the guest; confirm DSH containers and `hermes-gateway.service` are running.

## Incident log template
- Date/time and timezone:
- Reporter:
- Impact:
- Symptoms and evidence:
- Actions taken:
- Recovery/validation:
- Follow-up items:
