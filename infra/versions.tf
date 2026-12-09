terraform {
  required_version = ">= 1.17.0, < 2.0.0"

  required_providers {
    azurerm = {
      source = "hashicorp/azurerm"
      # Pinned to the newest 5.x minor at F1 time; .terraform.lock.hcl records the exact build.
      version = "~> 5.16.0"
    }
  }
}
