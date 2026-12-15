# Cloud-init guest shape: full clone of the node's Golden image template,
# virtio-scsi-pci, serial console, admin user and static address from cloud-init.
module "profiles" {
  source = "../profiles"
}

locals {
  profile = var.profile == null ? null : module.profiles.profiles[var.profile]

  cores     = var.cores != null ? var.cores : try(local.profile.cores, null)
  memory    = var.memory != null ? var.memory : try(local.profile.memory, null)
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
  scsi_hardware = "virtio-scsi-pci"
  boot_order    = ["scsi0"]

  clone {
    vm_id        = var.template_vm_id
    node_name    = var.node_name
    datastore_id = var.datastore
    full         = true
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
    floating  = 0
  }

  disk {
    datastore_id = var.datastore
    interface    = "scsi0"
    size         = local.disk_size
    iothread     = false
    discard      = "on"
    aio          = "io_uring"
    file_format  = "raw"
  }

  network_device {
    bridge      = var.bridge
    mac_address = var.mac_address
    model       = "virtio"
    firewall    = var.nic_firewall
  }

  # USB passthrough by mapping name. The mapping is created once by root in Datacenter > Resource Mappings.
  dynamic "usb" {
    for_each = var.usb_mappings
    content {
      mapping = usb.value
      usb3    = true
    }
  }

  serial_device {}

  vga {
    type = "serial0"
  }

  initialization {
    datastore_id = var.datastore
    interface    = "ide2"

    dns {
      servers = var.dns_servers
    }

    ip_config {
      ipv4 {
        address = var.ipv4_address
        gateway = var.ipv4_gateway
      }
    }

    user_account {
      username = var.admin_user
      keys     = var.ssh_public_keys
    }
  }

  lifecycle {
    # clone only matters when the guest is created; on an imported guest it would
    # force replacement. operating_system is not set on the live cloud-init guests.
    ignore_changes = [clone, operating_system]

    precondition {
      condition     = local.cores != null && local.memory != null && local.disk_size != null
      error_message = "Set a profile, or set cores, memory and disk_size explicitly."
    }
  }
}
