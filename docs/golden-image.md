# Golden image

The Golden image is the Ubuntu LTS Proxmox template every cloud-init Standard VM is cloned from. VM storage is per node, so each node needs its own template.

## Source

| Item | Value |
|---|---|
| OS | Ubuntu Server 26.04 LTS (codename "resolute") |
| File | `ubuntu-26.04-server-cloudimg-amd64.img` |
| URL | `https://cloud-images.ubuntu.com/releases/resolute/release/ubuntu-26.04-server-cloudimg-amd64.img` |
| Size | Changes with each Ubuntu build (859,090,944 bytes on 2026-11-01; 865,115,136 earlier) |
| SHA-256 | From the `SHA256SUMS` file in the same folder; record the value of the build you stage |

Check the checksum on download. If Ubuntu publishes a newer build, update the checksum here when you replace the file.

## Why the image is staged by hand

The Proxmox API token cannot download files (that needs `Sys.Audit` on the node) and cannot change storage settings or delete files. It **can** upload, so an administrator or the token can stage the image on a node with the Import content type already enabled (it is a cluster-wide storage setting, so enabling it once covers both nodes).

## Staging steps (once per node that needs a template)

1. In the Proxmox UI, open **Datacenter > Storage > local > Edit** and tick **Import** under Content. This allows the storage to hold disk images. It does not affect existing files.
2. On your computer, rename the downloaded file so it ends in `.qcow2` (`ubuntu-26.04-server-cloudimg-amd64.qcow2`). Ubuntu's `.img` files are qcow2 disks, and Proxmox picks the disk format from the file extension. An `.img` upload is renamed `.img.raw`, which makes Proxmox read the qcow2 file as a raw disk, and the VM then cannot boot (it reads under 1 MB of its disk and hangs).
3. Open the node, then storage `local`, then the **Import** tab, and upload the renamed file. Confirm the name still ends in `.qcow2`.
   API alternative (no UI): `curl -k -H "Authorization: PVEAPIToken=<token>" -F content=import -F filename=@ubuntu-26.04-server-cloudimg-amd64.qcow2 https://<node>:8006/api2/json/nodes/<node>/storage/local/upload`. The token cannot delete a bad upload, so check the file first.
4. Set `image_file_id` in the Stack's `terraform.tfvars` to `local:import/<that file name>`.

A file uploaded under **ISO Images** cannot be used; Proxmox only imports disks from storage content type Import.

## What the Stack builds

`terraform/homelab/stacks/templates` creates one template per run on the node you name: 2 cores, 2048 MB, a 16 GB `scsi0` disk imported from the image, `virtio-scsi-pci`, guest agent on, normal (not serial) console, no unused disks, no start on boot. The node's cloud-init drive is added when a guest is cloned, not stored in the template.

The two hand-built templates the old k3s cluster was cloned from were deleted on 2026-10-19 after nothing depended on them. Both remaining nodes now have a Golden image template: `templates` builds the one on `pve`, and `templates-<node>` (a copy of the Stack with its own state) builds the one on the second node from `local:import/ubuntu-26.04-server-cloudimg-amd64.qcow2`. Template IDs differ per node. A guest is cloned from the template on the node it is created on.

## Known limits

- The template does not yet install `qemu-guest-agent`, so the first `terraform apply` of a clone waits until the Baseline role installs it (about two minutes of apparent hang). Add the package to the image to remove this.

- Cloning is node-local: a guest on a node needs the template on that same node.
- The Stack manages one node per state. Building a template on another node means a separate working copy (or workspace) with that node's name and a free template ID.
