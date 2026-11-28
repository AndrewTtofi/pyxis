output "resource_group_name" {
  description = "Resource group that holds the stack."
  value       = local.resource_group_name
}

output "web_url" {
  description = "Public URL of the web app."
  value       = local.web_url
}

output "api_url" {
  description = "Public URL of the API (the web image's NEXT_PUBLIC_API_URL)."
  value       = local.api_url
}

output "environment_name" {
  description = "Container Apps environment name."
  value       = module.platform.environment_name
}

output "environment_default_domain" {
  description = "Container Apps environment default domain."
  value       = module.platform.default_domain
}

output "acr_name" {
  description = "Container registry name (for `az acr build --registry`)."
  value       = module.registry.name
}

output "acr_login_server" {
  description = "Container registry login server."
  value       = module.registry.login_server
}

output "postgres_host" {
  description = "PostgreSQL flexible server FQDN."
  value       = module.database.host
}

output "postgres_admin_user" {
  description = "PostgreSQL administrator login."
  value       = module.database.admin_user
}

output "database_url" {
  description = "The API's DATABASE_URL (sensitive: `terraform output -raw database_url`)."
  value       = module.database.database_url
  sensitive   = true
}

output "log_analytics_workspace_name" {
  description = "Log Analytics workspace with the container logs."
  value       = module.platform.log_analytics_workspace_name
}

output "images" {
  description = "Images the apps run (the placeholder until image_tag is set)."
  value = {
    api = local.api_image
    web = local.web_image
  }
}

output "uses_placeholder_images" {
  description = "true while the apps run the placeholder image: build the images and apply again with image_tag."
  value       = local.use_placeholder
}

output "grafana_url" {
  description = "Grafana URL when enable_monitoring is true, otherwise null."
  value       = var.enable_monitoring ? module.monitoring[0].grafana_url : null
}

output "grafana_admin_password" {
  description = "Grafana admin password (user admin) when enable_monitoring is true."
  value       = var.enable_monitoring ? module.monitoring[0].grafana_admin_password : null
  sensitive   = true
}
