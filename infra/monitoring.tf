# Telemetry: the Foundry account and the Key Vault send their diagnostic logs to one
# workspace. The daily cap keeps a runaway loop from costing more than a few cents;
# 30 days is the free retention of the PerGB2018 tier (decision F2-D6).
resource "azurerm_log_analytics_workspace" "this" {
  name                = "log-${var.project_name}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  sku                 = "PerGB2018"
  retention_in_days   = 30
  daily_quota_gb      = 0.5

  tags = local.tags
}

resource "azurerm_monitor_diagnostic_setting" "foundry" {
  name                       = "diag-to-log"
  target_resource_id         = azurerm_cognitive_account.foundry.id
  log_analytics_workspace_id = azurerm_log_analytics_workspace.this.id

  enabled_log {
    category_group = "allLogs"
  }

  enabled_metric {
    category = "AllMetrics"
  }
}

resource "azurerm_monitor_diagnostic_setting" "key_vault" {
  name                       = "diag-to-log"
  target_resource_id         = azurerm_key_vault.this.id
  log_analytics_workspace_id = azurerm_log_analytics_workspace.this.id

  enabled_log {
    category = "AuditEvent"
  }
}
