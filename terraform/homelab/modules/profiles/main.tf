# Single source of truth for guest sizes. Imported guests that differ from
# every Profile pass explicit overrides to the guest module instead.
locals {
  profiles = {
    small = {
      cores     = 1
      memory    = 2048
      balloon   = 1024
      disk_size = 16
    }
    medium = {
      cores     = 2
      memory    = 4096
      balloon   = null
      disk_size = 32
    }
    large = {
      cores     = 4
      memory    = 6144
      balloon   = null
      disk_size = 128
    }
    memory-heavy = {
      cores     = 2
      memory    = 12288
      balloon   = null
      disk_size = 128
    }
  }
}

output "profiles" {
  description = "Map of Profile name to cores, memory (MB), balloon (MB or null) and disk size (GB)."
  value       = local.profiles
}
