output "resource_group_name" {
  description = "Project resource group."
  value       = azurerm_resource_group.this.name
}

# Names only. Never output keys, connection strings or anything that carries the
# subscription ID (resource IDs do): outputs end up in terminals and recordings.
output "ai_account_name" {
  description = "Foundry (AI Services) account name, also its custom subdomain."
  value       = azurerm_cognitive_account.foundry.name
}

output "ai_project_name" {
  description = "Foundry project name."
  value       = azurerm_cognitive_account_project.foundry.name
}

output "openai_base_url" {
  description = "OpenAI-compatible v1 base URL of the account."
  value       = "https://${azurerm_cognitive_account.foundry.custom_subdomain_name}.openai.azure.com/openai/v1"
}

output "deployment_names" {
  description = "Deployment names (equal to the model names)."
  value = {
    chat  = azurerm_cognitive_deployment.chat.name
    embed = azurerm_cognitive_deployment.embed.name
  }
}

output "key_vault_name" {
  description = "Key Vault that holds the Foundry API key (written by scripts/sync-foundry-key.sh)."
  value       = azurerm_key_vault.this.name
}

output "log_analytics_workspace_name" {
  description = "Workspace that receives the diagnostic logs."
  value       = azurerm_log_analytics_workspace.this.name
}
