---
tags: [guide, proxmox]
---
# Proxmox VE

## What it is
Proxmox VE is the virtualisation platform. It runs each guest as a QEMU virtual machine. It has a web page, a command line and an API.

## How it is used here
- **Two nodes in one cluster.** `pve` is the large node. The second node is small. Names of other nodes stay private.
- **Quorum is 2 of 2.** With one node down, nobody can create, migrate or start guests from the API. Running guests keep running.
- **Storage:** `local` holds images and templates. `local-lvm` holds guest disks.
- **Templates:** each node has its own Golden image template. A clone must stay on the node of its template.
- **API token:** Terraform uses one token. It can upload files. It cannot download files, delete files or change storage settings.

## Reach it
- Web page: `https://<node-address>:8006`. The certificate is self-signed.
- Shell: SSH to the node as `root`, or open the node shell in the web page.

## Everyday commands (on a node)
```sh
pvecm status                  # cluster and quorum: expect Total votes: 2, Quorate: Yes
qm list                       # guests on this node
qm config <id>                # one guest's settings, including pending changes
qm start <id>   /   qm shutdown <id>   /   qm stop <id>
qm terminal <id>              # serial console (cloud-init guests have one)
pvecm expected 1              # EMERGENCY ONLY: restore writes with one node up
```

## Ask the API from anywhere
```sh
curl -sk -H "Authorization: PVEAPIToken=<user>@<realm>!<name>=<secret>" \
  https://<node-address>:8006/api2/json/cluster/resources?type=vm
```
The token is in the Stack's `terraform.tfvars`.

## Gotchas found here
- A Stack's `node_name` must match the node where the guest really runs. A mismatch makes Terraform plan a replacement.
- A memory or core change on a running guest stays **pending** until the guest restarts. `qm config` shows the pending value.
- A new clone has no guest agent until Baseline installs it. See [[Guide-Cloud-Init-and-Golden-Image]].
- Never run `pvecm expected 1` while both nodes are up.
- Removing a node for good: copy `/etc/pve/nodes/<node>` first, then `pvecm delnode <node>`.

More: [[operations-runbook]], [[proxmox-inventory]], [[homelab-vm-shapes]].
