# Key Vault is the system of record for the Foundry API key. Terraform creates the
# vault and the one role assignment only; the secret itself is written by
# scripts/sync-foundry-key.sh after apply, run by a human in the secrets terminal
# (overview 3.1, R2-2). Do not add an azurerm_key_vault_secret here: in the same
# apply the role and the firewall rule may not be effective yet (403), and the key
# would land in state a second time.
resource "azurerm_key_vault" "this" {
  name                = "kv-ftg-${local.suffix}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  tenant_id           = data.azurerm_client_config.current.tenant_id
  sku_name            = "standard"

  rbac_authorization_enabled = true

  # Purge protection would block the purge-on-destroy that every demo relies on.
  purge_protection_enabled   = false
  soft_delete_retention_days = 7

  # D7: default deny, only the one allowed IPv4 address.
  public_network_access_enabled = true
  network_acls {
    default_action = "Deny"
    bypass         = "AzureServices"
    ip_rules       = [var.allowed_ip]
  }

  tags = local.tags
}

# The human who runs Terraform (the signed-in Azure CLI user) may write and read
# secrets in this vault only. Nothing else gets a role from this project.
resource "azurerm_role_assignment" "kv_secrets_officer" {
  scope                = azurerm_key_vault.this.id
  role_definition_name = "Key Vault Secrets Officer"
  principal_id         = data.azurerm_client_config.current.object_id
}
