# finance Role (meridian): a new Standard VM cloned from the Golden image on its own node.
# It replaces the hand-built guest of the same VM ID, name, MAC and address, which was destroyed
# after a vzdump backup. Shape: one `module "guest"` on modules/vm-cloudinit.
# Sizing: the `medium` Profile (4096 MB, 32 GB) with 4 cores, as the old guest had. The finance
# site is deployed from its own repository, so this guest only gets Baseline and Docker.
module "guest" {
  source = "../../modules/vm-cloudinit"

  node_name      = var.node_name
  vm_id          = var.vm_id
  name           = var.name
  template_vm_id = var.template_vm_id
  profile        = "medium"
  cores          = 4

  mac_address     = var.mac_address
  ipv4_address    = var.ipv4_address
  ipv4_gateway    = var.ipv4_gateway
  ssh_public_keys = var.ssh_public_keys
  dns_servers     = var.dns_servers
  tags            = var.tags
  description     = var.description
}
