# Pyxis on Azure Container Apps (docs/deploy-azure.md). CC BY-SA 4.0.

terraform {
  required_version = ">= 1.17.0, < 2.0.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 5.15"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.9"
    }
  }

  # Remote state in an Azure Storage blob, created once by the setup in docs/deploy-azure.md.
  # Everything account-specific comes from `terraform init -backend-config=...`, so nothing here
  # names a subscription. To try it without a storage account, copy backend_override.tf.example to
  # backend_override.tf (git-ignored): state then stays in a local file.
  backend "azurerm" {}
}
