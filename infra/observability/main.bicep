@description('Azure region for all resources')
param location string

@description('Azure Monitor Workspace name')
param amwName string

@description('Azure Managed Grafana name')
param amgName string

@description('Tags to apply to resources')
param tags object = {}

resource amw 'Microsoft.Monitor/accounts@2023-04-03' = {
  name: amwName
  location: location
  tags: tags
}

resource amg 'Microsoft.Dashboard/grafana@2023-09-01' = {
  name: amgName
  location: location
  tags: tags
  sku: {
    name: 'Standard'
    tier: 'Standard'
  }
  properties: {
    zoneRedundancy: 'Disabled'
    publicNetworkAccess: 'Enabled'
  }
}

@description('Resource ID of Azure Monitor Workspace')
output amwId string = amw.id

@description('Resource ID of Managed Grafana')
output amgId string = amg.id

@description('Managed Grafana endpoint URL')
output amgUrl string = amg.properties.endpoint
