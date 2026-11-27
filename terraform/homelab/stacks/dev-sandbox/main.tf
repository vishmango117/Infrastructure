# dev-sandbox Role: an older-shape Live VM, imported as found.
module "dev_sandbox" {
  source = "../../modules/vm-legacy"

  node_name = var.node_name
  vm_id     = var.vm_id
  name      = var.name
  cores     = 4
  memory    = 4096

  disk_size   = 96
  mac_address = var.mac_address

  cpu_type      = "x86-64-v2-AES"
  agent_enabled = true
  on_boot       = false
  started       = var.started
  disk_iothread = true
  startup       = { order = 2 }
  boot_order    = ["scsi0", "net0"]
  tags          = var.tags
  description   = var.description
}
