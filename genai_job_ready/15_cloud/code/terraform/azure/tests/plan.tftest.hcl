mock_provider "azurerm" {}

run "no_keys_no_public_access" {
  command = plan

  assert {
    condition     = !azurerm_cognitive_account.foundry.local_auth_enabled
    error_message = "API keys must be off."
  }
  assert {
    condition = (!azurerm_cognitive_account.foundry.public_network_access_enabled
    && !azurerm_search_service.rag.public_network_access_enabled)
    error_message = "No public endpoints."
  }
  assert {
    condition     = !startswith(azurerm_cognitive_deployment.chat.sku[0].name, "Global")
    error_message = "Global deployments may process data outside India."
  }
  assert {
    condition     = length(azurerm_private_dns_zone_virtual_network_link.all) == 4
    error_message = "Every private DNS zone must be linked to the app network."
  }
  assert {
    condition = (azurerm_role_assignment.call_models.role_definition_name
    == "Cognitive Services OpenAI User")
    error_message = "The app needs model use only."
  }
}
