# Resource-group budget (decision D4). It is deleted together with the resource
# group on destroy. The subscription-level budget is created once in the portal
# and is not managed here.

locals {
  # Azure requires the start date to be the first day of a month and within the
  # current time grain; plantimestamp() is UTC.
  budget_start_date = formatdate("YYYY-MM-'01T00:00:00Z'", plantimestamp())

  budget_notifications = [
    { threshold = 80, threshold_type = "Actual" },
    { threshold = 100, threshold_type = "Actual" },
    { threshold = 100, threshold_type = "Forecasted" },
  ]
}

resource "azurerm_consumption_budget_resource_group" "rg" {
  name              = "budget-${local.rg_name}"
  resource_group_id = azurerm_resource_group.this.id
  amount            = var.rg_budget_amount
  time_grain        = "Monthly"

  time_period {
    start_date = local.budget_start_date
  }

  dynamic "notification" {
    for_each = local.budget_notifications
    content {
      enabled        = true
      operator       = "GreaterThan"
      threshold      = notification.value.threshold
      threshold_type = notification.value.threshold_type
      contact_emails = [var.budget_contact_email]
      contact_roles  = ["Owner"]
    }
  }

  lifecycle {
    # The start date is fixed when the budget is created; later plans in another
    # month must not try to move it.
    ignore_changes = [time_period]
  }
}
