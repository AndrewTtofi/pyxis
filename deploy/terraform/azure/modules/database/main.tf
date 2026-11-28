# Azure Database for PostgreSQL flexible server (Burstable B1ms, 32 GB) with database "app".

resource "random_password" "admin" {
  count = var.admin_password == null ? 1 : 0

  length           = 32
  special          = true
  override_special = "-_.~" # URL-safe; DATABASE_URL escapes it anyway
  min_lower        = 2
  min_upper        = 2
  min_numeric      = 2
}

locals {
  admin_password = var.admin_password != null ? var.admin_password : random_password.admin[0].result
}

resource "azurerm_postgresql_flexible_server" "this" {
  name                          = var.name
  location                      = var.location
  resource_group_name           = var.resource_group_name
  version                       = var.postgres_version
  sku_name                      = "B_Standard_B1ms"
  storage_mb                    = 32768
  backup_retention_days         = 7
  geo_redundant_backup_enabled  = false
  public_network_access_enabled = true
  administrator_login           = var.admin_user
  administrator_password        = local.admin_password
  tags                          = var.tags

  lifecycle {
    # Azure picks an availability zone when the server is created; don't fight it afterwards.
    ignore_changes = [zone]
  }
}

resource "azurerm_postgresql_flexible_server_database" "app" {
  name      = "app"
  server_id = azurerm_postgresql_flexible_server.this.id
  charset   = "UTF8"
  collation = "en_US.utf8"
}

# TLS only (the Azure default, pinned so nobody turns it off by hand).
resource "azurerm_postgresql_flexible_server_configuration" "require_tls" {
  name      = "require_secure_transport"
  server_id = azurerm_postgresql_flexible_server.this.id
  value     = "ON"
}

# 0.0.0.0-0.0.0.0 is Azure's "allow Azure services" rule: the Container Apps reach the server, the
# internet doesn't. A VNet-integrated server is the production upgrade.
resource "azurerm_postgresql_flexible_server_firewall_rule" "azure_services" {
  name             = "AllowAzureServices"
  server_id        = azurerm_postgresql_flexible_server.this.id
  start_ip_address = "0.0.0.0"
  end_ip_address   = "0.0.0.0"
}
