# Authentication: Azure CLI login. Subscription and tenant come from the
# ARM_SUBSCRIPTION_ID and ARM_TENANT_ID environment variables, never from files.
provider "azurerm" {
  # Register nothing automatically: Terraform must not change subscription-wide
  # settings. Resource providers this project needs are registered by hand once
  # (F1 manual step 1.2 for Microsoft.Consumption; F2 manual step 1.4 for the rest).
  resource_provider_registrations = "none"

  features {
    resource_group {
      # Refuse to delete the resource group if something outside Terraform landed in it.
      prevent_deletion_if_contains_resources = true
    }

    # Soft delete: AI Services accounts, Key Vaults and Log Analytics workspaces stay
    # reserved after deletion, so a rebuild with the same name would fail. Every demo
    # ends with destroy, so destroy must purge them (ADR-006, decision F2-D7).
    cognitive_account {
      purge_soft_delete_on_destroy = true
    }

    key_vault {
      purge_soft_delete_on_destroy    = true
      recover_soft_deleted_key_vaults = true
    }

    log_analytics_workspace {
      permanently_delete_on_destroy = true
    }
  }
}
