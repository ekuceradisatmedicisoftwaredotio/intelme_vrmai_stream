@description('Resource group location')
param location string

@description('Base name prefix')
param baseName string

@description('Container registry login server (e.g., acrllmdev.azurecr.io)')
param acrLoginServer string

@description('Image tag to deploy')
param imageTag string

@description('Key Vault resource id')
param keyVaultId string

var planName = '${baseName}-qa-plan'
var appName  = '${baseName}-qa-app'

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
      appSettings: [
        { name: 'WEBSITE_RUN_FROM_PACKAGE', value: '0' }
        { name: 'DOCKER_REGISTRY_SERVER_URL', value: 'https://${acrLoginServer}' }
        { name: 'WEBSITES_PORT', value: '8001' }
        { name: 'KEYVAULT_URI', value: reference(keyVaultId, '2019-09-01').properties.vaultUri }
        { name: 'APPINSIGHTS_CONNECTION_STRING', value: '' }
      ]
    }
  }
}

resource mi 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${baseName}-qa-mi'
  location: location
}

resource assign 'Microsoft.Web/sites@2023-12-01' existing = {
  name: app.name
}

resource identityAssign 'Microsoft.Web/sites/managedIdentities@2023-12-01' = {
  name: 'default'
  parent: assign
  properties: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${mi.id}': {}
    }
  }
}

// Grant Key Vault Secrets User to MI
resource kvRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(mi.id, keyVaultId, 'b86a8fe4-44ce-4948-aee5-eccb2c155cd7')
  scope: keyVaultId
  properties: {
    principalId: mi.properties.principalId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '4633458b-17de-408a-b874-0445c86b69e6') // Key Vault Secrets User
    principalType: 'ServicePrincipal'
  }
}

output appUrl string = 'https://${app.properties.defaultHostName}'

