@description('Name of the API Management service')
param apimName string = 'streamllm-apim'

@description('Backend service URL (AKS LoadBalancer)')
param backendServiceUrl string = ''

@description('Public IP name')
param publicIpName string = 'streamllm-apim-ip'

@description('VNet name')
param vnetName string = 'streamllm-apim-vnet'

@description('Subnet name')
param subnetName string = 'apim-subnet'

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
          networkSecurityGroup: {
            id: nsg.id
          }
        }
      }
    ]
  }
}

// Network Security Group (required for API Management)
resource nsg 'Microsoft.Network/networkSecurityGroups@2023-09-01' = {
  name: '${vnetName}-nsg'
  location: resourceGroup().location
  properties: {
    securityRules: [
      {
        name: 'AllowHTTPS'
        properties: {
          priority: 100
          protocol: 'Tcp'
          access: 'Allow'
          direction: 'Inbound'
          sourceAddressPrefix: '*'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '443'
        }
      }
      {
        name: 'AllowHTTP'
        properties: {
          priority: 110
          protocol: 'Tcp'
          access: 'Allow'
          direction: 'Inbound'
          sourceAddressPrefix: '*'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '80'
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
      domainNameLabel: 'streamllm-webhook-apim-${uniqueString(resourceGroup().id)}'
    }
  }
}

// API Management Service
resource apim 'Microsoft.ApiManagement/service@2023-05-01-preview' = {
  name: apimName
  location: resourceGroup().location
  sku: {
    name: 'Developer'
    capacity: 1
  }
  properties: {
    publisherName: 'StreamLLM Team'
    publisherEmail: 'admin@streamllm.com'
    virtualNetworkType: 'External'
    virtualNetworkConfiguration: {
      subnetResourceId: vnet.properties.subnets[0].id
    }
    publicIpAddressId: publicIp.id
    enableClientCertificate: false
  }
}

// API
resource api 'Microsoft.ApiManagement/service/apis@2023-05-01-preview' = {
  parent: apim
  name: 'streamllm-webhook'
  properties: {
    displayName: 'StreamLLM Webhook API'
    description: 'API for ElevenLabs webhook integration'
    path: 'webhooks'
    protocols: [
      'https'
    ]
    serviceUrl: backendServiceUrl
  }
}

// API Operation
resource apiOperation 'Microsoft.ApiManagement/service/apis/operations@2023-05-01-preview' = {
  parent: api
  name: 'elevenlabs-webhook'
  properties: {
    displayName: 'ElevenLabs Webhook'
    method: 'POST'
    urlTemplate: '/elevenlabs'
    description: 'Webhook endpoint for ElevenLabs call events'
  }
}

// Output the HTTPS endpoint
output httpsEndpoint string = 'https://${apim.properties.gatewayUrl}'
output publicIpAddress string = publicIp.properties.ipAddress
output apimName string = apim.name
