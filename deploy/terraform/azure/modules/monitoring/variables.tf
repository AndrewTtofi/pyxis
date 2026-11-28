variable "prefix" {
  description = "Name prefix: the apps are <prefix>-prometheus and <prefix>-grafana."
  type        = string
}

variable "resource_group_name" {
  description = "Resource group to create the apps in."
  type        = string
}

variable "container_app_environment_id" {
  description = "Container Apps environment (the same one as the api and web)."
  type        = string
}

variable "api_host" {
  description = "Public hostname of the API Container App, scraped at https://<api_host>/metrics."
  type        = string
}

variable "prometheus_image" {
  description = "Prometheus image (same version as deploy/monitoring/compose.yml)."
  type        = string
  default     = "prom/prometheus:v3.16.0"
}

variable "grafana_image" {
  description = "Grafana image (same version as deploy/monitoring/compose.yml)."
  type        = string
  default     = "grafana/grafana:13.3.2"
}

variable "tags" {
  description = "Tags for the apps."
  type        = map(string)
}
