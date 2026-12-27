// Azure: a Foundry resource with no API keys and no public access. NOT DEPLOYED.
param location string = resourceGroup().location
@minLength(2)
param name string = 'acme-foundry-demo'

resource foundry 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: name
  location: location
  kind: 'AIServices'
  sku: { name: 'S0' }
  identity: { type: 'SystemAssigned' }
  properties: {
    customSubDomainName: name
    disableLocalAuth: true            // Entra ID only, no keys
    publicNetworkAccess: 'Disabled'   // then add a private endpoint
    allowProjectManagement: true
  }
}

output endpoint string = foundry.properties.endpoint
