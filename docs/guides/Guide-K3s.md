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
