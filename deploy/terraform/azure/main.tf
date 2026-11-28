# Pyxis on Azure (docs/deploy-azure.md):
#   resource group
#   platform:   Log Analytics -> Container Apps environment (web + api run here)
#   registry:   Azure Container Registry, Basic (the images, built with `az acr build`)
#   database:   PostgreSQL flexible server, Burstable B1ms, database "app", TLS required
#   api, web:   the two Container Apps
#   monitoring: optional Prometheus + Grafana Container Apps (enable_monitoring)

resource "azurerm_resource_group" "this" {
  count    = var.create_resource_group ? 1 : 0
  name     = var.resource_group_name
  location = var.location
  tags     = var.tags
}

data "azurerm_resource_group" "existing" {
  count = var.create_resource_group ? 0 : 1
  name  = var.resource_group_name
}

# ACR and Postgres names are public DNS names, so they need a globally unique suffix. It is created
# once and kept in the state, so the names never change between applies.
resource "random_string" "suffix" {
  length  = 6
  lower   = true
  upper   = false
  numeric = true
  special = false
}

locals {
  resource_group_name = var.create_resource_group ? azurerm_resource_group.this[0].name : data.azurerm_resource_group.existing[0].name
  suffix              = random_string.suffix.result

  api_name = "${var.prefix}-api"
  web_name = "${var.prefix}-web"
  # The default domain is known as soon as the environment exists, so the URLs (and the web image's
  # NEXT_PUBLIC_API_URL) are fixed before either app is created.
  api_url = "https://${local.api_name}.${module.platform.default_domain}"
  web_url = "https://${local.web_name}.${module.platform.default_domain}"

  use_placeholder = var.image_tag == ""
  api_image       = local.use_placeholder ? var.placeholder_image : "${module.registry.login_server}/pyxis-api:${var.image_tag}"
  web_image       = local.use_placeholder ? var.placeholder_image : "${module.registry.login_server}/pyxis-web:${var.image_tag}"

  # Settings every deployment needs; api_settings can override them.
  base_settings = {
    CORS_ORIGINS                = local.web_url
    PUBLIC_WEB_URL              = local.web_url
    PUBLIC_API_URL              = local.api_url
    BOC_REDIRECT_URI            = "${local.web_url}/callback/boc"
    UVICORN_PROXY_HEADERS       = "true"
    UVICORN_FORWARDED_ALLOW_IPS = "*"
  }
  api_settings = merge(local.base_settings, var.api_settings)

  # The secret map itself is sensitive; its key names are not, and for_each needs them in the clear.
  api_secret_keys = nonsensitive(toset([for k, v in var.api_secrets : k if v != ""]))
  api_secrets = merge(
    { for k in local.api_secret_keys : k => var.api_secrets[k] },
    { DATABASE_URL = module.database.database_url },
    var.enable_monitoring ? { METRICS_TOKEN = module.monitoring[0].metrics_token } : {},
  )
}

module "platform" {
  source = "./modules/platform"

  prefix              = var.prefix
  location            = var.location
  resource_group_name = local.resource_group_name
  log_retention_days  = var.log_retention_days
  tags                = var.tags
}

module "registry" {
  source = "./modules/registry"

  name                = substr("${var.prefix}acr${local.suffix}", 0, 50)
  location            = var.location
  resource_group_name = local.resource_group_name
  tags                = var.tags
}

module "database" {
  source = "./modules/database"

  name                = substr("${var.prefix}-pg-${local.suffix}", 0, 63)
  location            = var.location
  resource_group_name = local.resource_group_name
  postgres_version    = var.postgres_version
  admin_user          = var.postgres_admin_user
  admin_password      = var.postgres_admin_password
  tags                = var.tags
}

module "api" {
  source = "./modules/container_app"

  name                         = local.api_name
  resource_group_name          = local.resource_group_name
  container_app_environment_id = module.platform.environment_id
  container_name               = "api"
  image                        = local.api_image
  placeholder                  = local.use_placeholder
  target_port                  = 8000
  health_path                  = "/health"
  env                          = local.api_settings
  secrets                      = local.api_secrets
  registry                     = module.registry.credentials
  min_replicas                 = var.api_min_replicas
  tags                         = var.tags
}

module "web" {
  source = "./modules/container_app"

  name                         = local.web_name
  resource_group_name          = local.resource_group_name
  container_app_environment_id = module.platform.environment_id
  container_name               = "web"
  image                        = local.web_image
  placeholder                  = local.use_placeholder
  target_port                  = 3000
  registry                     = module.registry.credentials
  min_replicas                 = var.web_min_replicas
  tags                         = var.tags
}

module "monitoring" {
  source = "./modules/monitoring"
  count  = var.enable_monitoring ? 1 : 0

  prefix                       = var.prefix
  resource_group_name          = local.resource_group_name
  container_app_environment_id = module.platform.environment_id
  api_host                     = "${local.api_name}.${module.platform.default_domain}"
  tags                         = var.tags
}
