# One public Container App (used for <prefix>-api and <prefix>-web).
# Secrets live as Container App secrets and reach the container as env vars that reference them.

locals {
  # Container Apps secret names are lowercase letters, digits and dashes.
  secret_keys = nonsensitive(toset(keys(var.secrets)))
  secret_name = { for k in local.secret_keys : k => lower(replace(k, "_", "-")) }

  # The placeholder image (first apply, before CI has built anything) serves port 80 and has no
  # /health, so it gets no probes.
  port        = var.placeholder ? 80 : var.target_port
  with_probes = !var.placeholder && var.health_path != null
}

resource "azurerm_container_app" "this" {
  name                         = var.name
  resource_group_name          = var.resource_group_name
  container_app_environment_id = var.container_app_environment_id
  revision_mode                = "Single" # a new image swaps over in one step
  tags                         = var.tags

  ingress {
    external_enabled           = true
    target_port                = local.port
    transport                  = "auto"
    allow_insecure_connections = false

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  registry {
    server               = var.registry.server
    username             = var.registry.username
    password_secret_name = "acr-password"
  }

  secret {
    name  = "acr-password"
    value = var.registry.password
  }

  dynamic "secret" {
    for_each = local.secret_keys
    content {
      name  = local.secret_name[secret.value]
      value = var.secrets[secret.value]
    }
  }

  template {
    min_replicas = var.min_replicas
    max_replicas = var.max_replicas

    container {
      name   = var.container_name
      image  = var.image
      cpu    = var.cpu
      memory = var.memory

      dynamic "env" {
        for_each = var.env
        content {
          name  = env.key
          value = env.value
        }
      }

      dynamic "env" {
        for_each = local.secret_keys
        content {
          name        = env.value
          secret_name = local.secret_name[env.value]
        }
      }

      dynamic "liveness_probe" {
        for_each = local.with_probes ? [1] : []
        content {
          transport        = "HTTP"
          path             = var.health_path
          port             = local.port
          initial_delay    = 20
          interval_seconds = 30
        }
      }

      dynamic "readiness_probe" {
        for_each = local.with_probes ? [1] : []
        content {
          transport        = "HTTP"
          path             = var.health_path
          port             = local.port
          initial_delay    = 10
          interval_seconds = 10
        }
      }
    }
  }
}
