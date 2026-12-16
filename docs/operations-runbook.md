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

## Incident log template
- Date/time and timezone:
- Reporter:
- Impact:
- Symptoms and evidence:
- Actions taken:
- Recovery/validation:
- Follow-up items:
