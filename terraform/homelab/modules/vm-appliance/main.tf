# Appliance / special guest shape: vendor OS or desktop guests where the disk bus,
# NIC model and boot order differ from the Standard VM shapes. Terraform creates
# the shell only; the OS install and configuration restore are manual.
resource "proxmox_virtual_environment_vm" "this" {
  node_name   = var.node_name
  vm_id       = var.vm_id
  name        = var.name
  description = var.description
  tags        = var.tags

  on_boot       = var.on_boot
  started       = var.started
  bios          = var.bios
  machine       = var.machine
  scsi_hardware = var.scsi_hardware
  boot_order    = var.boot_order

  dynamic "operating_system" {
    for_each = var.os_type == null ? [] : [var.os_type]
    content {
      type = operating_system.value
    }
  }

  dynamic "agent" {
    for_each = var.agent_enabled == null ? [] : [var.agent_enabled]
    content {
      enabled = agent.value
    }
  }

  cpu {
    cores   = var.cores
    sockets = 1
    type    = var.cpu_type
  }

  memory {
    dedicated = var.memory
    floating  = var.balloon
  }

  dynamic "disk" {
    for_each = var.disks
    content {
      datastore_id = disk.value.datastore_id
      interface    = disk.value.interface
      size         = disk.value.size
      iothread     = disk.value.iothread
      ssd          = disk.value.ssd
      file_format  = "raw"
    }
  }

  dynamic "cdrom" {
    for_each = var.cdroms
    content {
      file_id   = cdrom.value.file_id
      interface = cdrom.value.interface
    }
  }

  network_device {
    bridge       = var.bridge
    mac_address  = var.mac_address
    model        = var.nic_model
    firewall     = var.nic_firewall
    disconnected = var.nic_disconnected
  }

  dynamic "network_device" {
    for_each = var.extra_nics
    content {
      bridge       = network_device.value.bridge
      model        = network_device.value.model
      mac_address  = network_device.value.mac_address
      firewall     = network_device.value.firewall
      disconnected = network_device.value.disconnected
    }
  }

  lifecycle {
    # The provider does not read existing CD-ROM drives back on import, so it
    # would plan to add them. A new guest still gets cdroms attached on create.
    ignore_changes = [cdrom]
  }
}
