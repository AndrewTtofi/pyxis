output "name" {
  description = "Registry name (for `az acr build --registry`)."
  value       = azurerm_container_registry.this.name
}

output "login_server" {
  description = "Registry login server, e.g. pyxisacrabc123.azurecr.io."
  value       = azurerm_container_registry.this.login_server
}

output "credentials" {
  description = "Pull credentials for the Container Apps."
  sensitive   = true
  value = {
    server   = azurerm_container_registry.this.login_server
    username = azurerm_container_registry.this.admin_username
    password = azurerm_container_registry.this.admin_password
  }
}
