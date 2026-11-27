# Golden image template for the second node, the node that has none.
# shortcut: this node's `local` storage holds the Ubuntu cloud image under ISO content
# (local:iso/ubuntu-26.04-server-cloudimg-amd64.img), not Import; the API token cannot stage
# it itself (download-url needs Sys.Audit/Sys.Modify). Re-upload it as Import per docs/golden-image.md
# and switch image_file_id when that is done.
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
