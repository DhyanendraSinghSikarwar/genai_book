# Azure: a Foundry resource with no API keys and no public access, a model deployment,
# AI Search, and a private endpoint. NOT APPLIED.
terraform {
  required_providers {
    azurerm = { source = "hashicorp/azurerm", version = "5.16.0" }
  }
}

variable "subscription_id" { default = "00000000-0000-0000-0000-000000000000" }
provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
}

resource "azurerm_resource_group" "rag" {
  name     = "rg-policy-assistant"
  location = "southindia"
}

resource "azurerm_virtual_network" "app" {
  name                = "vnet-app"
  location            = azurerm_resource_group.rag.location
  resource_group_name = azurerm_resource_group.rag.name
  address_space       = ["10.1.0.0/16"]
}

resource "azurerm_subnet" "private" {
  name                 = "snet-private"
  resource_group_name  = azurerm_resource_group.rag.name
  virtual_network_name = azurerm_virtual_network.app.name
  address_prefixes     = ["10.1.1.0/24"]
}

resource "azurerm_cognitive_account" "foundry" {
  name                          = "acme-foundry"
  location                      = azurerm_resource_group.rag.location
  resource_group_name           = azurerm_resource_group.rag.name
  kind                          = "AIServices"
  sku_name                      = "S0"
  custom_subdomain_name         = "acme-foundry"
  project_management_enabled    = true
  local_auth_enabled            = false # Entra ID only, no keys
  public_network_access_enabled = false
  identity { type = "SystemAssigned" }
}

resource "azurerm_cognitive_deployment" "chat" {
  name                 = "policy-mini"
  cognitive_account_id = azurerm_cognitive_account.foundry.id
  model {
    format  = "OpenAI"
    name    = "gpt-5-mini" # check the region table and the retirement date
    version = "2025-08-07"
  }
  sku {
    name     = "ProvisionedManaged" # regional PTU: in-geography, billed per hour
    capacity = 25                   # documented regional minimum for this model
  }
}

resource "azurerm_search_service" "rag" {
  name                          = "acme-policy-search"
  location                      = azurerm_resource_group.rag.location
  resource_group_name           = azurerm_resource_group.rag.name
  sku                           = "standard"
  local_authentication_enabled  = false
  public_network_access_enabled = false
  semantic_search_sku           = "standard"
  identity { type = "SystemAssigned" }
}

# Private DNS: without the zones AND their links to the VNet, names resolve to public IPs.
locals {
  foundry_zones = ["privatelink.openai.azure.com", "privatelink.cognitiveservices.azure.com",
  "privatelink.services.ai.azure.com"]
  zones = concat(local.foundry_zones, ["privatelink.search.windows.net"])
}

resource "azurerm_private_dns_zone" "all" {
  for_each            = toset(local.zones)
  name                = each.value
  resource_group_name = azurerm_resource_group.rag.name
}

resource "azurerm_private_dns_zone_virtual_network_link" "all" {
  for_each            = toset(local.zones)
  name                = "link-app"
  private_dns_zone_id = azurerm_private_dns_zone.all[each.value].id
  virtual_network_id  = azurerm_virtual_network.app.id
}

resource "azurerm_private_endpoint" "foundry" {
  name                = "pe-foundry"
  location            = azurerm_resource_group.rag.location
  resource_group_name = azurerm_resource_group.rag.name
  subnet_id           = azurerm_subnet.private.id
  private_service_connection {
    name                           = "foundry"
    private_connection_resource_id = azurerm_cognitive_account.foundry.id
    subresource_names              = ["account"]
    is_manual_connection           = false
  }
  private_dns_zone_group {
    name                 = "foundry"
    private_dns_zone_ids = [for z in local.foundry_zones : azurerm_private_dns_zone.all[z].id]
  }
}

resource "azurerm_private_endpoint" "search" {
  name                = "pe-search"
  location            = azurerm_resource_group.rag.location
  resource_group_name = azurerm_resource_group.rag.name
  subnet_id           = azurerm_subnet.private.id
  private_service_connection {
    name                           = "search"
    private_connection_resource_id = azurerm_search_service.rag.id
    subresource_names              = ["searchService"]
    is_manual_connection           = false
  }
  private_dns_zone_group {
    name                 = "search"
    private_dns_zone_ids = [azurerm_private_dns_zone.all["privatelink.search.windows.net"].id]
  }
}

# The app's identity: it may call models and read the index, nothing else.
resource "azurerm_user_assigned_identity" "app" {
  name                = "id-policy-api"
  location            = azurerm_resource_group.rag.location
  resource_group_name = azurerm_resource_group.rag.name
}

resource "azurerm_role_assignment" "call_models" {
  scope                = azurerm_cognitive_account.foundry.id
  role_definition_name = "Cognitive Services OpenAI User"
  principal_id         = azurerm_user_assigned_identity.app.principal_id
}

resource "azurerm_role_assignment" "read_index" {
  scope                = azurerm_search_service.rag.id
  role_definition_name = "Search Index Data Reader"
  principal_id         = azurerm_user_assigned_identity.app.principal_id
}
