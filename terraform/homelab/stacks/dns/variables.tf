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

variable "nodes" {
  description = "dns guests keyed by a short label (dns-1 and dns-2), each a micro cloud-init guest."
  type = map(object({
    node_name       = string
    vm_id           = number
    name            = string
    template_vm_id  = number
    mac_address     = string
    ipv4_address    = string
    ipv4_gateway    = string
    tags            = optional(list(string), [])
    description     = optional(string)
  }))
}

variable "ssh_public_keys" {
  description = "Public SSH keys for the cloud-init administrator account. Supply from a gitignored variable file."
  type        = list(string)
}

variable "dns_servers" {
  description = "Upstream DNS servers handed to the guest."
  type        = list(string)
  default     = []
}
