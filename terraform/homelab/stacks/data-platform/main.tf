# data-platform Role: an older-shape Live VM, imported as found.
module "data_platform" {
  source = "../../modules/vm-legacy"

  node_name   = var.node_name
  vm_id       = var.vm_id
  name        = var.name
  cores       = 2
  memory      = 6144
  balloon     = 2048
  disk_size   = 32
  mac_address = var.mac_address

  cpu_type      = "kvm64"
  agent_enabled = true
  on_boot       = true
  started       = var.started
  disk_iothread = true
  boot_order    = ["scsi0", "net0"]
  tags          = var.tags
  description   = var.description
}
