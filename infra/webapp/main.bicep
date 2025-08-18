@description('Resource group location')
param location string

@description('Base name prefix')
param baseName string

@description('Container registry login server (e.g., acrllmdev.azurecr.io)')
param acrLoginServer string

@description('Image tag to deploy')
param imageTag string

@description('Key Vault name')
param keyVaultName string

@description('Azure Container Registry name')
param acrName string

var planName = '${baseName}-qa-plan'
var appName  = '${baseName}-qa-app'

// Existing resources
resource kv 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: keyVaultName
}

resource acr 'Microsoft.ContainerRegistry/registries@2023-01-01-preview' existing = {
  name: acrName
}

resource plan 'Microsoft.Web/serverfarms@2023-12-01' = {
  name: planName
  location: location
  sku: {
    name: 'P1v3'
    tier: 'PremiumV3'
    capacity: 1
  }
  kind: 'linux'
  properties: {
    reserved: true
  }
}

resource app 'Microsoft.Web/sites@2023-12-01' = {
  name: appName
  location: location
  kind: 'app,linux,container'
  properties: {
    serverFarmId: plan.id
    httpsOnly: true
    siteConfig: {
      linuxFxVersion: 'DOCKER|${acrLoginServer}/streamllm-qa:${imageTag}'
      acrUseManagedIdentityCreds: true
      acrUserManagedIdentityID: mi.id
      appSettings: [
        { name: 'WEBSITE_RUN_FROM_PACKAGE', value: '0' }
        { name: 'DOCKER_REGISTRY_SERVER_URL', value: 'https://${acrLoginServer}' }
        { name: 'WEBSITES_PORT', value: '8001' }
        { name: 'KEYVAULT_URI', value: kv.properties.vaultUri }
        { name: 'APPINSIGHTS_CONNECTION_STRING', value: '' }
      ]
    }
  }
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${mi.id}': {}
    }
  }
}

resource mi 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${baseName}-qa-mi'
  location: location
}

// Grant Key Vault Secrets User to MI
resource kvRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(mi.id, kv.id, 'b86a8fe4-44ce-4948-aee5-eccb2c155cd7')
  scope: kv
  properties: {
    principalId: mi.properties.principalId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '4633458b-17de-408a-b874-0445c86b69e6') // Key Vault Secrets User
    principalType: 'ServicePrincipal'
  }
}

// Grant AcrPull to MI so App Service can pull image from ACR using MI
resource acrPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(mi.id, acr.id, '7f951dda-4ed3-4680-a7ca-43fe172d538d')
  scope: acr
  properties: {
    principalId: mi.properties.principalId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d') // AcrPull
    principalType: 'ServicePrincipal'
  }
}

output appUrl string = 'https://${app.properties.defaultHostName}'

