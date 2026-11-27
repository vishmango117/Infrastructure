# ai-sandbox Role: an older-shape Live VM, hand-built and imported as found.
# No guest agent, no cloud-init and no start-on-boot; the sandbox may be off.
module "ai_sandbox" {
  source = "../../modules/vm-legacy"

  node_name = var.node_name
  vm_id     = var.vm_id
  name      = var.name
  cores     = 4
  memory    = 4096
  disk_size = 32

  mac_address = var.mac_address

  cpu_type      = "x86-64-v2-AES"
  agent_enabled = null
  on_boot       = false
  started       = var.started
  disk_iothread = true
  boot_order    = ["scsi0", "net0"]
  tags          = var.tags
  description   = var.description
}
