output "name" {
  description = "Container App name."
  value       = azurerm_container_app.this.name
}

output "fqdn" {
  description = "Public hostname of the app."
  value       = azurerm_container_app.this.ingress[0].fqdn
}

output "target_port" {
  description = "Port the ingress sends traffic to (80 while on the placeholder image)."
  value       = local.port
}

output "env" {
  description = "Plain environment variables of the container."
  value       = var.env
}

output "secret_names" {
  description = "Names of the Container App secrets (the values stay secret)."
  value       = concat(["acr-password"], values(local.secret_name))
}

output "latest_revision_name" {
  description = "Revision serving traffic after this apply."
  value       = azurerm_container_app.this.latest_revision_name
}
