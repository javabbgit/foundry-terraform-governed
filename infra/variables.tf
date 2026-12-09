variable "project_name" {
  description = "Project slug used in resource names and tags."
  type        = string
  default     = "foundry-terraform-governed"
}

variable "location" {
  description = "Azure region for every resource in this project."
  type        = string
  default     = "canadaeast"

  validation {
    condition     = var.location == "canadaeast"
    error_message = "Phase 1 runs in canadaeast only (decision D2)."
  }
}

variable "rg_budget_amount" {
  description = "Monthly budget for the project resource group, in the subscription's billing currency."
  type        = number
  default     = 20

  validation {
    condition     = var.rg_budget_amount >= 1 && var.rg_budget_amount <= 50
    error_message = "Resource-group budget must be between 1 and 50."
  }
}

variable "budget_contact_email" {
  description = "Address for budget alerts. Pass it as TF_VAR_budget_contact_email; never commit it."
  type        = string
  sensitive   = true

  validation {
    condition     = can(regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$", var.budget_contact_email))
    error_message = "budget_contact_email must be an e-mail address."
  }
}

variable "allowed_ip" {
  description = "The one public IPv4 address allowed through the Foundry and Key Vault firewalls (decision D7). Pass it as TF_VAR_allowed_ip; never commit it."
  type        = string
  sensitive   = true

  validation {
    condition = (
      can(regex("^(25[0-5]|2[0-4][0-9]|1?[0-9]?[0-9])(\\.(25[0-5]|2[0-4][0-9]|1?[0-9]?[0-9])){3}$", var.allowed_ip))
      && !can(regex("^(0\\.|10\\.|127\\.|169\\.254\\.|192\\.168\\.|172\\.(1[6-9]|2[0-9]|3[01])\\.|100\\.(6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7])\\.|22[4-9]\\.|2[3-5][0-9]\\.)", var.allowed_ip))
    )
    error_message = "allowed_ip must be one public IPv4 address (no CIDR; no private, loopback, CGNAT, multicast or reserved range)."
  }
}

variable "deployments" {
  description = "Model deployments. 'chat' goes to the Global gateway backend, 'embed' to the Canada (Regional) one (decisions D2, D6)."
  type = object({
    chat = object({
      model_name    = string
      model_format  = string
      model_version = string
      sku_name      = string
      capacity      = number
    })
    embed = object({
      model_name    = string
      model_version = string
      sku_name      = string
      capacity      = number
    })
  })
  default = {
    chat = {
      model_name    = "gpt-oss-120b"
      model_format  = "OpenAI-OSS"
      model_version = "4"
      sku_name      = "GlobalStandard"
      capacity      = 50
    }
    embed = {
      model_name    = "text-embedding-3-small"
      model_version = "1"
      sku_name      = "Standard"
      capacity      = 20
    }
  }

  validation {
    condition     = var.deployments.embed.sku_name == "Standard"
    error_message = "The embedding deployment must stay Standard (Regional): it is the only path for high-sensitivity content (D6)."
  }

  validation {
    condition     = var.deployments.chat.capacity >= 10 && var.deployments.chat.capacity <= 200 && var.deployments.embed.capacity >= 1 && var.deployments.embed.capacity <= 100
    error_message = "Capacity (thousand TPM) out of range: chat 10-200, embed 1-100."
  }
}
