variable "name" {
  description = "Container App name; also the first label of its URL."
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{0,30}[a-z0-9]$", var.name)) && !strcontains(var.name, "--")
    error_message = "A Container App name is 2-32 lowercase letters, digits and single dashes, starting with a letter."
  }
}

variable "resource_group_name" {
  description = "Resource group to create the app in."
  type        = string
}

variable "container_app_environment_id" {
  description = "Container Apps environment the app runs in."
  type        = string
}

variable "container_name" {
  description = "Name of the app's single container."
  type        = string
}

variable "image" {
  description = "Full image reference."
  type        = string
}

variable "placeholder" {
  description = "true while the app runs the public placeholder image (port 80, no probes)."
  type        = bool
  default     = false
}

variable "target_port" {
  description = "Port the container listens on."
  type        = number
}

variable "health_path" {
  description = "HTTP path for the liveness and readiness probes, or null for no probes."
  type        = string
  default     = null
}

variable "env" {
  description = "Plain environment variables."
  type        = map(string)
  default     = {}
}

variable "secrets" {
  description = "Secret environment variables; each becomes a Container App secret."
  type        = map(string)
  default     = {}
  sensitive   = true
}

variable "registry" {
  description = "Registry pull credentials (server, username, password)."
  type = object({
    server   = string
    username = string
    password = string
  })
  sensitive = true
}

variable "min_replicas" {
  description = "Replicas kept warm (0 = scale to zero)."
  type        = number
  default     = 1
}

variable "max_replicas" {
  description = "Replica ceiling."
  type        = number
  default     = 2
}

variable "cpu" {
  description = "vCPU per replica."
  type        = number
  default     = 0.5
}

variable "memory" {
  description = "Memory per replica; must match the CPU (0.5 vCPU = 1Gi)."
  type        = string
  default     = "1Gi"
}

variable "tags" {
  description = "Tags for the app."
  type        = map(string)
}
