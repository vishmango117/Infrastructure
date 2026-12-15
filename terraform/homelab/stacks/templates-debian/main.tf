# Debian 13 (trixie) cloud-image template for the node that hosts Proxmox Backup Server.
# Proxmox supports Backup Server on Debian only, so the pbs Role does not clone the Ubuntu Golden image.
# Stage the image first: download the Debian genericcloud amd64 qcow2 (checksum from the Debian cloud image
# page), rename it to end in .qcow2 and upload it on the node's Import tab (local storage, Import content).
resource "proxmox_virtual_environment_vm" "template" {

  node_name = var.node_name
  vm_id     = var.template_vm_id
  name      = var.template_name
  template  = var.is_template
  started   = false
  on_boot   = false

  bios          = "seabios"
  scsi_hardware = "virtio-scsi-pci"
  boot_order    = ["scsi0"]

  operating_system {
    type = "l26"
  }

  agent {
    enabled = true
  }

  cpu {
    cores   = 2
    sockets = 1
    type    = "host"
  }

  memory {
    dedicated = 2048
  }

  disk {
    datastore_id = var.vm_datastore
    interface    = "scsi0"
    import_from  = var.image_file_id
    size         = var.disk_size
    file_format  = "raw"
  }

  network_device {
    bridge = "vmbr0"
    model  = "virtio"
  }
}
