data "azurerm_client_config" "current" {}

locals {
  # Globally unique names (custom subdomain, Key Vault) need a suffix. It is derived
  # from the subscription and project, so it is stable across destroy / apply and
  # needs no extra provider; six hex characters of a hash reveal nothing usable
  # about the subscription (decision F2-D1).
  suffix = substr(sha1("${data.azurerm_client_config.current.subscription_id}/${var.project_name}"), 0, 6)

  ai_account_name = "ais-ftg-${local.suffix}"
  ai_project_name = "proj-ftg"
}

# Foundry account: kind AIServices with project management on, not the hub-based
# azurerm_ai_foundry (overview 3.1).
resource "azurerm_cognitive_account" "foundry" {
  name                = local.ai_account_name
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  kind                = "AIServices"
  sku_name            = "S0"

  # A custom subdomain is required for network rules and for projects.
  custom_subdomain_name      = local.ai_account_name
  project_management_enabled = true

  # Phase 1 authenticates with an API key (ADR-003): local auth stays on.
  local_auth_enabled = true

  # D7: reachable on the public endpoint, but only from the one allowed IPv4 address.
  public_network_access_enabled = true
  network_acls {
    default_action = "Deny"
    ip_rules       = [var.allowed_ip]
    bypass         = "AzureServices"
  }

  identity {
    type = "SystemAssigned"
  }

  tags = local.tags
}

resource "azurerm_cognitive_account_project" "foundry" {
  name                 = local.ai_project_name
  cognitive_account_id = azurerm_cognitive_account.foundry.id
  location             = azurerm_resource_group.this.location
  display_name         = "Foundry Terraform governed demo"
  description          = "Demo project for Demo Mortgage Co. (synthetic data only)."

  identity {
    type = "SystemAssigned"
  }

  tags = local.tags
}

# Two deployments, created one after the other: parallel writes on the
# same account are known to fail with a conflict. Deployment names equal the model
# names (overview 3.1, R2-3). No automatic version upgrades: results are tied to the
# listed model version.
resource "azurerm_cognitive_deployment" "chat" {
  name                   = var.deployments.chat.model_name
  cognitive_account_id   = azurerm_cognitive_account.foundry.id
  version_upgrade_option = "NoAutoUpgrade"

  model {
    format  = var.deployments.chat.model_format
    name    = var.deployments.chat.model_name
    version = var.deployments.chat.model_version
  }

  sku {
    name     = var.deployments.chat.sku_name
    capacity = var.deployments.chat.capacity
  }

  # Serialise all writes on the account: project first, then chat, then embed.
  depends_on = [azurerm_cognitive_account_project.foundry]
}

resource "azurerm_cognitive_deployment" "embed" {
  name                   = var.deployments.embed.model_name
  cognitive_account_id   = azurerm_cognitive_account.foundry.id
  version_upgrade_option = "NoAutoUpgrade"

  model {
    format  = "OpenAI"
    name    = var.deployments.embed.model_name
    version = var.deployments.embed.model_version
  }

  sku {
    name     = var.deployments.embed.sku_name
    capacity = var.deployments.embed.capacity
  }

  depends_on = [azurerm_cognitive_deployment.chat]
}
