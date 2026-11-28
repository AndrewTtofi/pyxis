# Offline checks of the stack's wiring: `terraform init -backend=false && terraform test`.
# The providers are mocked, so nothing talks to Azure and no credentials are needed.

mock_provider "azurerm" {
  # Azure IDs are validated, so the mocks return realistic ones.
  mock_resource "azurerm_log_analytics_workspace" {
    defaults = {
      id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/pyxis-rg/providers/Microsoft.OperationalInsights/workspaces/pyxis-logs"
    }
  }
  mock_resource "azurerm_container_app_environment" {
    defaults = {
      id             = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/pyxis-rg/providers/Microsoft.App/managedEnvironments/pyxis-env"
      default_domain = "calm-sea-123.westeurope.azurecontainerapps.io"
    }
  }
  mock_resource "azurerm_container_registry" {
    defaults = {
      login_server   = "pyxisacrabc123.azurecr.io"
      admin_username = "pyxisacrabc123"
      admin_password = "registry-password"
    }
  }
  mock_resource "azurerm_postgresql_flexible_server" {
    defaults = {
      id   = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/pyxis-rg/providers/Microsoft.DBforPostgreSQL/flexibleServers/pyxis-pg-abc123"
      fqdn = "pyxis-pg-abc123.postgres.database.azure.com"
    }
  }
}

mock_provider "random" {}

run "first_apply_uses_placeholder_images" {
  command = apply # mocked: nothing is created

  assert {
    condition     = output.uses_placeholder_images
    error_message = "With no image_tag the apps must start on the placeholder image."
  }

  assert {
    condition     = module.api.fqdn != "" && output.images.api == var.placeholder_image
    error_message = "The api app must run the placeholder image."
  }

  assert {
    condition     = output.api_url == "https://pyxis-api.calm-sea-123.westeurope.azurecontainerapps.io"
    error_message = "api_url must be derived from the environment's default domain."
  }

  assert {
    condition     = output.web_url == "https://pyxis-web.calm-sea-123.westeurope.azurecontainerapps.io"
    error_message = "web_url must be derived from the environment's default domain."
  }

  assert {
    condition     = output.grafana_url == null
    error_message = "Monitoring is off by default."
  }
}

run "release_with_secrets" {
  command = apply

  variables {
    image_tag               = "0123abc"
    create_resource_group   = true
    postgres_admin_password = "a-long-password/with+specials"
    api_settings            = { MOCK_MODE = "false", BOC_STORY = "overlay" }
    api_secrets = {
      BOC_CLIENT_SECRET = "s3cret"
      JCC_PASSWORD      = "" # empty: skipped
    }
  }

  assert {
    condition     = output.images.api == "pyxisacrabc123.azurecr.io/pyxis-api:0123abc" && output.images.web == "pyxisacrabc123.azurecr.io/pyxis-web:0123abc"
    error_message = "With image_tag set, both apps must run the registry images."
  }

  assert {
    condition     = output.database_url == "postgresql+psycopg://pyxisadmin:a-long-password%2Fwith%2Bspecials@pyxis-pg-abc123.postgres.database.azure.com:5432/app?sslmode=require"
    error_message = "DATABASE_URL must escape the password and require TLS."
  }

  assert {
    condition     = toset([for s in module.api.secret_names : s]) == toset(["acr-password", "boc-client-secret", "database-url"])
    error_message = "Empty secrets must be skipped and the rest stored as Container App secrets."
  }

  assert {
    condition     = module.api.env["MOCK_MODE"] == "false" && module.api.env["CORS_ORIGINS"] == output.web_url && module.api.env["BOC_REDIRECT_URI"] == "${output.web_url}/callback/boc"
    error_message = "api_settings must merge over the derived URLs."
  }

  assert {
    condition     = module.api.target_port == 8000 && module.web.target_port == 3000
    error_message = "The real images listen on 8000 (api) and 3000 (web)."
  }
}

run "custom_domain_overrides" {
  command = plan

  variables {
    image_tag    = "0123abc"
    api_settings = { CORS_ORIGINS = "https://pyxis.example.com" }
  }

  assert {
    condition     = module.api.env["CORS_ORIGINS"] == "https://pyxis.example.com"
    error_message = "A setting in api_settings must override the derived one."
  }
}

run "monitoring_adds_prometheus_and_grafana" {
  command = apply

  variables {
    image_tag         = "0123abc"
    enable_monitoring = true
  }

  assert {
    condition     = output.grafana_url != null
    error_message = "enable_monitoring must create Grafana."
  }

  assert {
    condition     = contains(module.api.secret_names, "metrics-token")
    error_message = "With monitoring, the API must require a METRICS_TOKEN."
  }
}

run "rejects_bad_prefix" {
  command = plan

  variables {
    prefix = "Pyxis_Prod"
  }

  expect_failures = [var.prefix]
}

run "rejects_database_url_in_settings" {
  command = plan

  variables {
    api_settings = { DATABASE_URL = "postgresql://elsewhere" }
  }

  expect_failures = [var.api_settings]
}
