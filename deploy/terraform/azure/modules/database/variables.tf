variable "name" {
  description = "Server name: 3-63 lowercase letters, digits and '-', globally unique."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", var.name))
    error_message = "A server name is 3-63 lowercase letters, digits and '-', not starting or ending with '-'."
  }
}

variable "location" {
  description = "Azure region."
  type        = string
}

variable "resource_group_name" {
  description = "Resource group to create the server in."
  type        = string
}

variable "postgres_version" {
  description = "PostgreSQL major version."
  type        = string
}

variable "admin_user" {
  description = "Administrator login."
  type        = string
}

variable "admin_password" {
  description = "Administrator password, or null to generate one."
  type        = string
  default     = null
  sensitive   = true
}

variable "tags" {
  description = "Tags for the server."
  type        = map(string)
}
