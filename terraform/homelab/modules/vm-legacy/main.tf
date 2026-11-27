# Older, hand-built guest shape: SeaBIOS, i440fx, virtio-scsi-single,
# one scsi0 boot disk, one virtio NIC with the Proxmox firewall flag, no cloud-init.
module "profiles" {
  source = "../profiles"
}

locals {
  profile = var.profile == null ? null : module.profiles.profiles[var.profile]

  cores     = var.cores != null ? var.cores : try(local.profile.cores, null)
  memory    = var.memory != null ? var.memory : try(local.profile.memory, null)
  balloon   = var.balloon != null ? var.balloon : try(local.profile.balloon, null)
  disk_size = var.disk_size != null ? var.disk_size : try(local.profile.disk_size, null)
}

resource "proxmox_virtual_environment_vm" "this" {
  node_name   = var.node_name
  vm_id       = var.vm_id
  name        = var.name
  description = var.description
  tags        = var.tags

  on_boot       = var.on_boot
  started       = var.started
  bios          = "seabios"
  scsi_hardware = "virtio-scsi-single"
  boot_order    = var.boot_order

  operating_system {
    type = var.os_type
  }

  dynamic "agent" {
    for_each = var.agent_enabled == null ? [] : [var.agent_enabled]
    content {
      enabled = agent.value
    }
  }

  cpu {
    cores   = local.cores
    sockets = 1
    type    = var.cpu_type
  }

  memory {
    dedicated = local.memory
    floating  = local.balloon
  }

  disk {
    datastore_id = var.disk_datastore
    interface    = "scsi0"
    size         = local.disk_size
    iothread     = var.disk_iothread
    file_format  = "raw"
  }

  dynamic "startup" {
    for_each = var.startup == null ? [] : [var.startup]
    content {
      order      = startup.value.order
      up_delay   = startup.value.up_delay
      down_delay = startup.value.down_delay
    }
  }

  network_device {
    bridge      = var.bridge
    mac_address = var.mac_address
    model       = "virtio"
    firewall    = var.nic_firewall
  }

  dynamic "cdrom" {
    for_each = var.installer_iso == null ? [] : [var.installer_iso]
    content {
      file_id   = cdrom.value
      interface = "ide2"
    }
  }

  lifecycle {
    # The provider does not read an existing CD-ROM drive back on import, so it
    # would plan to add it. A new guest still gets installer_iso attached on create.
    ignore_changes = [cdrom]

    precondition {
      condition     = local.cores != null && local.memory != null && local.disk_size != null
      error_message = "Set a profile, or set cores, memory and disk_size explicitly."
    }
  }
}
