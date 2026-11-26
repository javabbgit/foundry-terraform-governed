# Authentication: Azure CLI login. Subscription and tenant come from the
# ARM_SUBSCRIPTION_ID and ARM_TENANT_ID environment variables, never from files.
provider "azurerm" {
  # Register nothing automatically: Terraform must not change subscription-wide
  # settings. Resource providers this project needs are registered by hand once
  # (the F1 manual, step 1.2, for Microsoft.Consumption).
  resource_provider_registrations = "none"

  features {
    resource_group {
      # Refuse to delete the resource group if something outside Terraform landed in it.
      prevent_deletion_if_contains_resources = true
    }
  }
}
