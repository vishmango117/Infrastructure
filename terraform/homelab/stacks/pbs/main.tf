# pbs Role: Proxmox Backup Server, a new Standard VM cloned from the Debian template on the second node.
# Shape: one `module "guest"` on modules/vm-cloudinit, the same as bastion and ai-sandbox-03.
# Why Debian: Proxmox supports Backup Server on Debian only, so this Role does not use the Ubuntu Golden image.
# Sizing is explicit, not a Profile: 2 cores, 4096 MB (fixed, no balloon), 32 GB boot disk. The datastore is
# NOT on this disk; it is the 4 TB external drive, passed through as a USB mapping (see usb_mapping).
# The plan adds exactly one guest and changes no other Stack.
module "guest" {
  source = "../../modules/vm-cloudinit"

  node_name      = var.node_name
  vm_id          = var.vm_id
  name           = var.name
  template_vm_id = var.template_vm_id

  cores     = var.cores
  memory    = var.memory
  disk_size = var.disk_size

  on_boot       = true
  agent_enabled = true
  usb_mappings  = var.usb_mapping == null ? [] : [var.usb_mapping]

  mac_address     = var.mac_address
  ipv4_address    = var.ipv4_address
  ipv4_gateway    = var.ipv4_gateway
  ssh_public_keys = var.ssh_public_keys
  dns_servers     = var.dns_servers
  tags            = var.tags
  description     = var.description
}
