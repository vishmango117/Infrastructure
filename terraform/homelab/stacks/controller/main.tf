# controller Role: an older-shape Live VM, imported as found.
module "controller" {
  source = "../../modules/vm-legacy"

  node_name = var.node_name
  vm_id     = var.vm_id
  name      = var.name
  cores     = 2
  memory    = 3072

  disk_size   = 32
  mac_address = var.mac_address

  cpu_type      = "host"
  agent_enabled = null
  on_boot       = true
  started       = var.started
  disk_iothread = true
  boot_order    = ["scsi0", "net0"]
  tags          = var.tags
  description   = var.description
}
