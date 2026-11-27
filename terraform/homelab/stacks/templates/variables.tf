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

variable "node_name" {
  description = "Proxmox node that gets a Golden image template (the node that has none)."
  type        = string
}

variable "template_vm_id" {
  description = "VM ID of the template to create on that node."
  type        = number
}

variable "template_name" {
  description = "Name of the template."
  type        = string
  default     = "ubuntu-2604-template"
}

variable "is_template" {
  description = "Convert the guest into a template. Set false only for a throwaway test."
  type        = bool
  default     = true
}

variable "image_file_id" {
  description = "Volume ID of the staged cloud image on the node, for example local:import/<file>.qcow2."
  type        = string
  default     = "local:import/ubuntu-26.04-server-cloudimg-amd64.qcow2"
}

variable "vm_datastore" {
  description = "Datastore for the template disk."
  type        = string
  default     = "local-lvm"
}

variable "disk_size" {
  description = "Template boot disk size in GB."
  type        = number
  default     = 16
}
