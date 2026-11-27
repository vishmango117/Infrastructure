# firewall Role: an Appliance-shape Live VM, imported as found.
# Terraform records the shell only; the OS install and configuration restore are manual.
module "firewall" {
  source = "../../modules/vm-appliance"

  node_name   = var.node_name
  vm_id       = var.vm_id
  name        = var.name
  cores       = 1
  memory      = 2048
  balloon     = 1024
  mac_address = var.mac_address

  cpu_type      = "host"
  os_type       = null
  scsi_hardware = "virtio-scsi-single"
  agent_enabled = null
  on_boot       = false
  started       = var.started
  nic_model     = "e1000"
  boot_order    = ["ide0", "net0"]
  disks = [
    { interface = "ide0", datastore_id = "local-lvm", size = 16, iothread = false, ssd = false },
  ]
  cdroms = [
  ]
  tags        = var.tags
  description = var.description
}
