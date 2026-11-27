---
tags: [guide, cloud-init, golden-image]
---
# cloud-init and the Golden image

## What they are
- **cloud-init** configures a guest on first boot: user, SSH keys, network, DNS. Proxmox stores the settings on a small virtual drive (`ide2`).
- The **Golden image** is an Ubuntu LTS cloud image turned into a Proxmox template. Every cloud-init guest is a full clone of it.

## How it is used here
- Terraform's `vm-cloudinit` module sets the admin user (`administrator`), the static IPv4 address, the gateway, DNS servers and the SSH public key.
- Each node needs its own template. Template IDs differ per node. A clone cannot cross nodes.
- The image is Ubuntu Server LTS. The exact release and checksum are in [[golden-image]].

## Build a template (once per node)
1. In Proxmox, enable the **Import** content type on storage `local`.
2. Download the cloud image. Rename it so it ends in `.qcow2`.
3. Upload it on the node's **Import** tab.
4. Set `image_file_id = "local:import/<file>"` in the `templates` Stack's `terraform.tfvars`.
5. Run `terraform apply` in that Stack.

## Check a new guest
```sh
ssh -i <key> administrator@<guest-ip>
cloud-init status          # expect: status: done
hostnamectl                # hostname
ip -4 addr show eth0       # static address
systemctl is-active qemu-guest-agent
```

## Gotchas found here
- An upload under **ISO Images** cannot be imported. Use the **Import** tab.
- An `.img` file without the `.qcow2` rename boots as raw and hangs.
- The template has no `qemu-guest-agent`. Baseline installs it. Until then, `apt` may be locked by cloud-init updates. Wait for `cloud-init status` to say `done`.
- A rebuilt guest gets new SSH host keys. Remove the old line: `ssh-keygen -R <guest-ip>`.
- The cloud-init drive does not change a guest after first boot unless you regenerate it and reboot.
