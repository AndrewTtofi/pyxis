variable "prefix" {
  description = "Name prefix: the workspace is <prefix>-logs and the environment <prefix>-env."
  type        = string
}

variable "location" {
  description = "Azure region."
  type        = string
}

variable "resource_group_name" {
  description = "Resource group to create the resources in."
  type        = string
}

variable "log_retention_days" {
  description = "Days Log Analytics keeps the logs."
  type        = number
}

variable "tags" {
  description = "Tags for every resource."
  type        = map(string)
}
