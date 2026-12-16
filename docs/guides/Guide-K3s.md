---
tags: [guide, k3s, kubernetes]
---
# k3s

## What it is
k3s is a small Kubernetes. One server node runs the control plane. Agent nodes run workloads.

## How it is used here
- Stack `k3s-main`: one control-plane guest on the second node and two workers on `pve`.
- Ansible installs and joins it: roles `k3s_server` and `k3s_agent`, playbook `ansible/playbooks/k3s.yml`.
- The version is the variable `k3s_version` in `group_vars/k3s_main.yml`.
- The join token is `k3s_token` in `private.yml`.
- The k3s default pod and service networks are allowed through the host firewall. They are listed in `k3s_cluster_cidrs` in `private.yml`.
- Workloads are out of scope for this repository today. The workers may be powered off.
- The whole cluster is stopped. The control-plane guest was stopped to free 2 GiB on the second node for the monitoring guest (change `homelab-monitoring-foundation`). All three nodes set `started = false` and `on_boot = false` in the gitignored `terraform.tfvars`, so a node reboot does not start them.

## Starting the cluster again
1. Check the second node has 2 GiB free beyond what `monitoring-01` holds (see `docs/monitoring.md`, memory precheck).
2. In `terraform/homelab/stacks/k3s-main/terraform.tfvars`, set `started = true` and `on_boot = true` for each node you want (or delete both lines; the defaults in `variables.tf` are `true`).
3. Run `terraform plan`: it shows one in-place change per node. Apply it.
4. Workers that were off for long may need `sudo systemctl restart k3s-agent`.

Stopping it again is the same edit with `false`. Do not stop the guests only in the Proxmox UI: the next plan starts them again.

## Everyday commands
On the control-plane guest:
```sh
sudo k3s kubectl get nodes
sudo k3s kubectl get pods -A
sudo systemctl status k3s
```
The kubeconfig file is `/etc/rancher/k3s/k3s.yaml`. The role sets it to mode 600.

## Rebuild
1. Apply the `k3s-main` Stack.
2. Run `python3 ansible/inventory/generate.py`.
3. Run `ansible-playbook playbooks/k3s.yml`.

## Gotchas
- Each node clones the template on its own Proxmox node.
- A worker that was off for a long time may need `sudo systemctl restart k3s-agent`.
