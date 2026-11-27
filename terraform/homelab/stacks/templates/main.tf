# Golden image template on the node that has none. Existing templates on the other
# nodes were built by hand and are not managed here. The cloud image is staged on
# the node by hand (the API token cannot download files); see docs/golden-image.md.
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
