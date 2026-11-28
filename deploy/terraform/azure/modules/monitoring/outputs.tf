output "metrics_token" {
  description = "Bearer token the API requires on /metrics (passed to the API as METRICS_TOKEN)."
  value       = random_password.metrics_token.result
  sensitive   = true
}

output "grafana_url" {
  description = "Public Grafana URL."
  value       = "https://${azurerm_container_app.grafana.ingress[0].fqdn}"
}

output "grafana_admin_password" {
  description = "Grafana admin password (user admin)."
  value       = random_password.grafana_admin.result
  sensitive   = true
}
