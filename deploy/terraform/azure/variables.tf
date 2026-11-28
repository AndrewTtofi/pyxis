# ---------------------------------------------------------------------------------------------
# Where and what to call it
# ---------------------------------------------------------------------------------------------

variable "prefix" {
  description = "Short lowercase prefix for every resource name. The apps become <prefix>-api and <prefix>-web."
  type        = string
  default     = "pyxis"

  validation {
    condition     = can(regex("^[a-z][a-z0-9]{2,11}$", var.prefix))
    error_message = "prefix must be 3-12 characters: lowercase letters and digits, starting with a letter."
  }
}

variable "location" {
  description = "Azure region for every resource."
  type        = string
  default     = "westeurope"

  validation {
    condition     = can(regex("^[a-z0-9]+$", var.location))
    error_message = "location is an Azure region name such as westeurope or northeurope (lowercase, no spaces)."
  }
}

variable "resource_group_name" {
  description = "Resource group that holds the stack."
  type        = string
  default     = "pyxis-rg"

  validation {
    condition     = can(regex("^[-\\w._()]{1,90}$", var.resource_group_name)) && !endswith(var.resource_group_name, ".")
    error_message = "resource_group_name must be 1-90 letters, digits, '-', '_', '.', '(' or ')' and must not end with a dot."
  }
}

variable "create_resource_group" {
  description = "true: Terraform creates (and on destroy deletes) the resource group. false: use an existing one, as the CI identity does (it is Contributor on that group only)."
  type        = bool
  default     = true
}

variable "tags" {
  description = "Tags added to every resource."
  type        = map(string)
  default = {
    app     = "pyxis"
    licence = "CC-BY-SA-4.0"
  }
}

# ---------------------------------------------------------------------------------------------
# Images
# ---------------------------------------------------------------------------------------------

variable "image_tag" {
  description = <<-EOT
    Tag of the pyxis-api and pyxis-web images in this stack's registry (CI uses the commit SHA).
    Empty on the very first apply: the registry is still empty, so both apps start on a public
    placeholder image. Build the images, then apply again with the tag (docs/deploy-azure.md).
  EOT
  type        = string
  default     = ""

  validation {
    condition     = var.image_tag == "" || can(regex("^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$", var.image_tag))
    error_message = "image_tag must be a valid image tag (letters, digits, '_', '.', '-'; at most 128 characters)."
  }
}

variable "placeholder_image" {
  description = "Public image the apps run before the real images exist. It must serve HTTP on port 80."
  type        = string
  default     = "mcr.microsoft.com/k8se/quickstart:latest"
}

# ---------------------------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------------------------

variable "postgres_version" {
  description = "PostgreSQL major version offered by Azure Database for PostgreSQL flexible server."
  type        = string
  default     = "17"

  validation {
    condition     = can(regex("^1[6-9]$", var.postgres_version))
    error_message = "postgres_version must be a supported major version such as 16 or 17."
  }
}

variable "postgres_admin_user" {
  description = "PostgreSQL administrator login."
  type        = string
  default     = "pyxisadmin"

  validation {
    condition     = can(regex("^[a-z][a-z0-9_]{2,62}$", var.postgres_admin_user)) && !contains(["admin", "administrator", "root", "postgres", "azure_superuser", "azure_pg_admin", "guest", "public"], var.postgres_admin_user)
    error_message = "postgres_admin_user must be 3-63 lowercase letters, digits or '_', start with a letter, and not be a reserved name (admin, root, postgres, ...)."
  }
}

variable "postgres_admin_password" {
  description = "PostgreSQL administrator password. Leave null to let Terraform generate one (kept only in the state)."
  type        = string
  default     = null
  sensitive   = true

  validation {
    condition     = var.postgres_admin_password == null || try(length(var.postgres_admin_password) >= 16, false)
    error_message = "postgres_admin_password must be at least 16 characters (or null to generate one)."
  }
}

# ---------------------------------------------------------------------------------------------
# API settings
# ---------------------------------------------------------------------------------------------

variable "api_settings" {
  description = <<-EOT
    Plain (non-secret) API environment variables, e.g. { MOCK_MODE = "false", BOC_STORY = "overlay" }.
    CORS_ORIGINS, PUBLIC_WEB_URL, PUBLIC_API_URL and BOC_REDIRECT_URI default to the Container Apps
    URLs; set them here to override (for example with a custom domain).
  EOT
  type        = map(string)
  default     = { MOCK_MODE = "true" }

  validation {
    condition     = alltrue([for k in keys(var.api_settings) : can(regex("^[A-Z][A-Z0-9_]*$", k))])
    error_message = "api_settings keys must be UPPER_SNAKE_CASE environment variable names."
  }

  validation {
    condition     = !contains(keys(var.api_settings), "DATABASE_URL")
    error_message = "DATABASE_URL is built from the managed Postgres server; don't set it in api_settings."
  }
}

variable "api_secrets" {
  description = <<-EOT
    Secret API environment variables, e.g. { BOC_CLIENT_SECRET = "..." }. They become Container App
    secrets referenced by the env vars, never plain values. Empty values are skipped, so CI can pass
    every optional secret whether it is set or not.
  EOT
  type        = map(string)
  default     = {}
  sensitive   = true

  validation {
    condition     = alltrue([for k in keys(var.api_secrets) : can(regex("^[A-Z][A-Z0-9_]*$", k))])
    error_message = "api_secrets keys must be UPPER_SNAKE_CASE environment variable names."
  }
}

# ---------------------------------------------------------------------------------------------
# Scale and cost
# ---------------------------------------------------------------------------------------------

variable "api_min_replicas" {
  description = "API replicas kept warm. 1 = no cold start (right for a live demo); 0 = scale to zero when idle (cheapest, the first request after a pause waits a few seconds)."
  type        = number
  default     = 1

  validation {
    condition     = var.api_min_replicas >= 0 && var.api_min_replicas <= 2 && floor(var.api_min_replicas) == var.api_min_replicas
    error_message = "api_min_replicas must be 0, 1 or 2."
  }
}

variable "web_min_replicas" {
  description = "Web replicas kept warm (see api_min_replicas)."
  type        = number
  default     = 1

  validation {
    condition     = var.web_min_replicas >= 0 && var.web_min_replicas <= 2 && floor(var.web_min_replicas) == var.web_min_replicas
    error_message = "web_min_replicas must be 0, 1 or 2."
  }
}

variable "log_retention_days" {
  description = "Days the Log Analytics workspace keeps container logs."
  type        = number
  default     = 30

  validation {
    condition     = var.log_retention_days >= 30 && var.log_retention_days <= 730
    error_message = "log_retention_days must be between 30 and 730."
  }
}

# ---------------------------------------------------------------------------------------------
# Optional monitoring
# ---------------------------------------------------------------------------------------------

variable "enable_monitoring" {
  description = "Also run Prometheus (internal only, scrapes the API's /metrics) and Grafana (public, admin login) as Container Apps. Off by default: logs already go to Log Analytics."
  type        = bool
  default     = false
}
