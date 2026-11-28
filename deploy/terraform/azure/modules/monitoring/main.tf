# Optional monitoring (enable_monitoring = true): Prometheus and Grafana as two small Container Apps.
#   <prefix>-prometheus  internal ingress only; scrapes https://<api>/metrics with a bearer token
#   <prefix>-grafana     public, admin login, Prometheus provisioned as the default data source
# Both keep their data on the replica's disk, so a restart starts the history again. That is enough
# to show a dashboard during a demo; Azure Monitor managed Prometheus + Azure Managed Grafana is the
# durable option (docs/deploy-azure.md, "Monitoring").

resource "random_password" "metrics_token" {
  length  = 40
  special = false
}

resource "random_password" "grafana_admin" {
  length  = 24
  special = false
}

locals {
  prometheus_name = "${var.prefix}-prometheus"
  grafana_name    = "${var.prefix}-grafana"

  prometheus_config = yamlencode({
    global = {
      scrape_interval     = "15s"
      evaluation_interval = "15s"
      external_labels     = { stack = "pyxis-azure" }
    }
    scrape_configs = [
      {
        job_name       = "pyxis-api"
        scheme         = "https"
        metrics_path   = "/metrics"
        authorization  = { credentials = random_password.metrics_token.result }
        static_configs = [{ targets = ["${var.api_host}:443"], labels = { service = "api" } }]
      },
    ]
  })

  grafana_datasources = yamlencode({
    apiVersion = 1
    datasources = [
      {
        name      = "Prometheus"
        uid       = "prometheus"
        type      = "prometheus"
        access    = "proxy"
        url       = "http://${local.prometheus_name}" # apps in one environment reach each other by name
        isDefault = true
        editable  = false
        jsonData  = { timeInterval = "15s" }
      },
    ]
  })
}

resource "azurerm_container_app" "prometheus" {
  name                         = local.prometheus_name
  resource_group_name          = var.resource_group_name
  container_app_environment_id = var.container_app_environment_id
  revision_mode                = "Single"
  tags                         = var.tags

  ingress {
    external_enabled = false
    target_port      = 9090
    transport        = "http"

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  # A secret volume turns every secret into a file named after it: this one is the config.
  secret {
    name  = "prometheus-yml"
    value = local.prometheus_config
  }

  template {
    min_replicas = 1
    max_replicas = 1

    container {
      name   = "prometheus"
      image  = var.prometheus_image
      cpu    = 0.25
      memory = "0.5Gi"
      args = [
        "--config.file=/etc/pyxis/prometheus-yml",
        "--storage.tsdb.path=/prometheus",
        "--storage.tsdb.retention.time=7d",
      ]

      volume_mounts {
        name = "config"
        path = "/etc/pyxis"
      }

      volume_mounts {
        name = "data"
        path = "/prometheus"
      }
    }

    volume {
      name         = "config"
      storage_type = "Secret"
    }

    volume {
      name         = "data"
      storage_type = "EmptyDir"
    }
  }
}

resource "azurerm_container_app" "grafana" {
  name                         = local.grafana_name
  resource_group_name          = var.resource_group_name
  container_app_environment_id = var.container_app_environment_id
  revision_mode                = "Single"
  tags                         = var.tags

  ingress {
    external_enabled           = true
    target_port                = 3000
    transport                  = "auto"
    allow_insecure_connections = false

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  secret {
    name  = "admin-password"
    value = random_password.grafana_admin.result
  }

  # Secret names can't hold a dot and Grafana only reads *.yaml, so this one file is mounted with
  # sub_path under the name Grafana expects.
  secret {
    name  = "datasources-yaml"
    value = local.grafana_datasources
  }

  template {
    min_replicas = 1
    max_replicas = 1

    container {
      name   = "grafana"
      image  = var.grafana_image
      cpu    = 0.25
      memory = "0.5Gi"

      env {
        name  = "GF_SECURITY_ADMIN_USER"
        value = "admin"
      }

      env {
        name        = "GF_SECURITY_ADMIN_PASSWORD"
        secret_name = "admin-password"
      }

      env {
        name  = "GF_USERS_ALLOW_SIGN_UP"
        value = "false"
      }

      env {
        name  = "GF_AUTH_ANONYMOUS_ENABLED"
        value = "false"
      }

      volume_mounts {
        name     = "secrets"
        path     = "/etc/grafana/provisioning/datasources/prometheus.yaml"
        sub_path = "datasources-yaml"
      }
    }

    volume {
      name         = "secrets"
      storage_type = "Secret"
    }
  }

  depends_on = [azurerm_container_app.prometheus]
}
