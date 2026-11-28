# Azure Container Registry (Basic). CI builds the images inside it with `az acr build`.

resource "azurerm_container_registry" "this" {
  name                = var.name
  location            = var.location
  resource_group_name = var.resource_group_name
  sku                 = "Basic"
  # The apps pull with the registry's admin credentials, so a Contributor-only deploy identity is
  # enough (no role assignment). A managed identity with AcrPull is the production upgrade
  # (docs/deploy-azure.md, "Hardening later").
  admin_enabled = true
  tags          = var.tags
}
