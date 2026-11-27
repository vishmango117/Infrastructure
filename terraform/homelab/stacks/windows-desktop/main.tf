# windows-desktop Role: an Appliance-shape Live VM, imported as found.
# Terraform records the shell only; the OS install and configuration restore are manual.
module "windows_desktop" {
  source = "../../modules/vm-appliance"

  node_name = var.node_name
  vm_id     = var.vm_id
  name      = var.name
  cores     = 4
  memory    = 8192

  mac_address = var.mac_address

  cpu_type      = "host"
  os_type       = "win11"
  scsi_hardware = "virtio-scsi-single"
  agent_enabled = null
  on_boot       = false
  started       = var.started
  nic_model     = "virtio"
  boot_order    = ["scsi0", "ide2", "net0", "ide0"]
  disks = [
    { interface = "scsi0", datastore_id = "local-lvm", size = 64, iothread = true, ssd = false },
  ]
  # The VirtIO drivers disc on ide0 cannot be modelled (one CD-ROM block per VM);
  # attach it by hand when rebuilding. See the recovery runbook.
  cdroms = [
    { interface = "ide2", file_id = "local:iso/Windows11.iso" },
  ]
  tags        = var.tags
  description = var.description
}
