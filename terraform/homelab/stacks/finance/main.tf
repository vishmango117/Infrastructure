# finance Role: an older-shape Live VM, hand-built and running. The installer
# image is still attached and listed in its boot order; this Stack records that as found.
module "finance" {
  source = "../../modules/vm-legacy"

  node_name   = var.node_name
  vm_id       = var.vm_id
  name        = var.name
  profile     = "medium"
  cores       = 4
  mac_address = var.mac_address

  cpu_type      = "x86-64-v2-AES"
  agent_enabled = null
  on_boot       = false
  started       = var.started
  boot_order    = ["scsi0", "ide2", "net0"]
  installer_iso = var.installer_iso
  tags          = var.tags
  description   = var.description
}
