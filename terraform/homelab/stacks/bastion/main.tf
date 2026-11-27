# bastion Role (the jumpbox): a new Standard VM cloned from the Golden image on the second node.
# Shape: one `module "guest"` on modules/vm-cloudinit, the same as ai-sandbox-03.
# The name is `bastion`, not `JumpBox`: the guest named JumpBox is the stopped RustDesk guest of the
# remote-access Stack. Sizing is the `small` Profile (1 core / 2048 MB / 16 GB): the guest runs sshd
# and tailscaled only. The plan adds exactly one guest and changes no other Stack.
module "guest" {
  source = "../../modules/vm-cloudinit"

  node_name      = var.node_name
  vm_id          = var.vm_id
  name           = var.name
  template_vm_id = var.template_vm_id
  profile        = "small"

  mac_address     = var.mac_address
  ipv4_address    = var.ipv4_address
  ipv4_gateway    = var.ipv4_gateway
  ssh_public_keys = var.ssh_public_keys
  dns_servers     = var.dns_servers
  tags            = var.tags
  description     = var.description
}
