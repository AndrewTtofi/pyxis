output "host" {
  description = "Server FQDN."
  value       = azurerm_postgresql_flexible_server.this.fqdn
}

output "admin_user" {
  description = "Administrator login."
  value       = azurerm_postgresql_flexible_server.this.administrator_login
}

output "database_url" {
  description = "SQLAlchemy URL for the app database, TLS required."
  sensitive   = true
  value       = "postgresql+psycopg://${var.admin_user}:${urlencode(local.admin_password)}@${azurerm_postgresql_flexible_server.this.fqdn}:5432/${azurerm_postgresql_flexible_server_database.app.name}?sslmode=require"
}
