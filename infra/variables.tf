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
