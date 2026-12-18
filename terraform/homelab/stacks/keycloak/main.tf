# keycloak Role: the central identity server (Keycloak and its database), a new Standard VM cloned
# from the Ubuntu Golden image on the second node. Change: openspec/changes/keycloak-central-sso.
# Shape: one `module "guest"` on modules/vm-cloudinit, the same as bastion and pbs.
# Why Ubuntu: the `docker` role installs from Docker's Ubuntu repository only.
# Sizing is the owner's Micro-plus tier (2 cores / 2048 MB, fixed with no balloon / 16 GB boot disk),
# set explicitly because no Profile matches: the repo `small` Profile has one core and a balloon
# minimum. The plan adds exactly one guest and changes no other Stack.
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

  mac_address     = var.mac_address
  ipv4_address    = var.ipv4_address
  ipv4_gateway    = var.ipv4_gateway
  ssh_public_keys = var.ssh_public_keys
  dns_servers     = var.dns_servers
  tags            = var.tags
  description     = var.description
}
