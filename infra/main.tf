locals {
  rg_name = "rg-${var.project_name}"

  tags = {
    project     = var.project_name
    managed-by  = "terraform"
    environment = "demo"
    repo        = "github.com/javabbgit/${var.project_name}"
  }
}

resource "azurerm_resource_group" "this" {
  name     = local.rg_name
  location = var.location
  tags     = local.tags
}
