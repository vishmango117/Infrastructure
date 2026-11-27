# New OPNsense firewall, built from scratch. Terraform creates the shell only; the owner
# runs the installer once from the Proxmox console and creates an API key, then the Ansible
# opnsense role applies the configuration. The LAN device is created disconnected so the
# firewall cannot answer on, or hand out addresses to, the home network. It is not in the
# network path until the owner decides on a design.
module "firewall" {
  source = "../../modules/vm-appliance"

  node_name   = var.node_name
  vm_id       = var.vm_id
  name        = var.name
  description = "OPNsense firewall built from scratch. Not in the network path."
  cores       = 2
  memory      = 4096

  cpu_type      = "host"
  os_type       = null
  scsi_hardware = "virtio-scsi-single"
  agent_enabled = null
  on_boot       = true
  started       = true
  boot_order    = ["scsi0", "ide2", "net0"]

  disks = [
    { interface = "scsi0", datastore_id = "local-lvm", size = 20, iothread = true, ssd = false },
  ]
  cdroms = [
    { interface = "ide2", file_id = var.installer_iso },
  ]

  nic_model    = "virtio"
  mac_address  = var.wan_mac_address
  nic_firewall = false

  nic_disconnected = var.wan_disconnected

  extra_nics = [
    {
      bridge       = var.lan_bridge
      model        = "virtio"
      mac_address  = var.lan_mac_address
      firewall     = false
      disconnected = true
    },
  ]
}
