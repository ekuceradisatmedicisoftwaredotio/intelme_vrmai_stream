@description('Name of the Application Gateway')
param appGatewayName string = 'streamllm-https-gateway'

@description('Backend IP address (will be AKS LoadBalancer IP)')
param backendIpAddress string = ''

@description('Public IP name')
param publicIpName string = 'streamllm-https-ip'

@description('VNet name')
param vnetName string = 'streamllm-https-vnet'

@description('Subnet name')
param subnetName string = 'gateway-subnet'

// Virtual Network
resource vnet 'Microsoft.Network/virtualNetworks@2023-09-01' = {
  name: vnetName
  location: resourceGroup().location
  properties: {
    addressSpace: {
      addressPrefixes: [
        '10.0.0.0/16'
      ]
    }
    subnets: [
      {
        name: subnetName
        properties: {
          addressPrefix: '10.0.1.0/24'
        }
      }
    ]
  }
}

// Public IP Address
resource publicIp 'Microsoft.Network/publicIPAddresses@2023-09-01' = {
  name: publicIpName
  location: resourceGroup().location
  sku: {
    name: 'Standard'
  }
  properties: {
    publicIPAllocationMethod: 'Static'
    dnsSettings: {
      domainNameLabel: 'streamllm-webhook-https'
    }
  }
}

// Application Gateway - Basic infrastructure only
resource appGateway 'Microsoft.Network/applicationGateways@2023-09-01' = {
  name: appGatewayName
  location: resourceGroup().location
  properties: {
    sku: {
      name: 'Standard_v2'
      tier: 'Standard_v2'
      capacity: 1
    }
    gatewayIPConfigurations: [
      {
        name: 'gatewayIPConfig'
        properties: {
          subnet: {
            id: vnet.properties.subnets[0].id
          }
        }
      }
    ]
    frontendIPConfigurations: [
      {
        name: 'frontendIPConfig'
        properties: {
          publicIPAddress: {
            id: publicIp.id
          }
        }
      }
    ]
    frontendPorts: [
      {
        name: 'httpPort'
        properties: {
          port: 80
        }
      }
    ]
    backendAddressPools: [
      {
        name: 'backendPool'
        properties: {
          backendAddresses: empty(backendIpAddress) ? [] : [
            {
              ipAddress: backendIpAddress
            }
          ]
        }
      }
    ]
    backendHttpSettingsCollection: [
      {
        name: 'httpSettings'
        properties: {
          port: 80
          protocol: 'Http'
          cookieBasedAffinity: 'Disabled'
          requestTimeout: 30
        }
      }
    ]
    httpListeners: []
    requestRoutingRules: []
  }
}

// Output the basic endpoint (we'll configure routing via Azure CLI)
output httpEndpoint string = 'http://${publicIp.properties.dnsSettings.fqdn}'
output publicIpAddress string = publicIp.properties.ipAddress
output appGatewayName string = appGateway.name
