variable "pm_endpoint" {
  description = "Proxmox API endpoint, for example https://<node>:8006/."
  type        = string
}

variable "pm_api_token" {
  description = "Proxmox API token in the form <user>@<realm>!<name>=<secret>."
  type        = string
  sensitive   = true
}

variable "pm_insecure" {
  description = "Skip TLS verification (the nodes use self-signed certificates)."
  type        = bool
  default     = true
}

variable "ssh_public_keys" {
  description = "Public SSH keys for the admin user on every k3s node."
  type        = list(string)
}

variable "dns_servers" {
  description = "DNS servers handed to the k3s nodes."
  type        = list(string)
  default     = []
}

variable "nodes" {
  description = "k3s nodes keyed by a short label. One control-plane node and two workers, spread over at least two Proxmox nodes (the cluster has two)."
  type = map(object({
    node_name      = string
    vm_id          = number
    name           = string
    template_vm_id = number
    cores          = number
    memory         = number
    disk_size      = number
    mac_address    = optional(string)
    ipv4_address   = string
    ipv4_gateway   = string
    tags           = list(string)
    on_boot        = optional(bool, true)
    started        = optional(bool, true)
    agent_enabled  = optional(bool)
    description    = optional(string)
  }))
}
