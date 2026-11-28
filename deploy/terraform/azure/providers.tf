provider "azurerm" {
  features {
    resource_group {
      # `terraform destroy` must never empty a resource group someone else put things in.
      prevent_deletion_if_contains_resources = true
    }
  }

  # The deploy identity is Contributor on one resource group only, so it can't register resource
  # providers. The subscription owner registers them once (docs/deploy-azure.md, setup step 1).
  resource_provider_registrations = "none"

  # Credentials come from the environment: ARM_SUBSCRIPTION_ID, ARM_TENANT_ID, ARM_CLIENT_ID and
  # ARM_USE_OIDC=true in GitHub Actions, or an `az login` session on a laptop.
}
