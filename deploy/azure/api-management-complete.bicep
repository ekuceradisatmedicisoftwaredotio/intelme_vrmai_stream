// Complete Azure API Management setup following Microsoft best practices
// Reference: https://learn.microsoft.com/en-us/azure/api-management/

@description('Name of the API Management service')
param apimServiceName string = 'streamllm-apim-${uniqueString(resourceGroup().id)}'

@description('The email address of the owner of the service')
param publisherEmail string = 'admin@streamllm.com'

@description('The name of the owner of the service')
param publisherName string = 'StreamLLM'

@description('The pricing tier of this API Management service')
@allowed([
  'Developer'
  'Standard'
  'Premium'
])
param sku string = 'Developer'

@description('The instance size of this API Management service.')
@allowed([
  1
  2
])
param skuCount int = 1

@description('Backend service URL')
param backendServiceUrl string

@description('Location for all resources.')
param location string = resourceGroup().location

// API Management Service - Simplified approach per Microsoft guidelines
resource apiManagement 'Microsoft.ApiManagement/service@2023-05-01-preview' = {
  name: apimServiceName
  location: location
  sku: {
    name: sku
    capacity: skuCount
  }
  properties: {
    publisherEmail: publisherEmail
    publisherName: publisherName
    // Use None for simplicity - External VNet integration adds complexity
    virtualNetworkType: 'None'
  }
}

// Wait for APIM to be ready before creating dependent resources
resource webhookApi 'Microsoft.ApiManagement/service/apis@2023-05-01-preview' = {
  parent: apiManagement
  name: 'webhook-api'
  properties: {
    displayName: 'Webhook API'
    description: 'API for webhook endpoints'
    protocols: ['https', 'http']
    path: 'webhooks'
    serviceUrl: backendServiceUrl
  }
}

// ElevenLabs webhook operation
resource elevenLabsOperation 'Microsoft.ApiManagement/service/apis/operations@2023-05-01-preview' = {
  parent: webhookApi
  name: 'elevenlabs-webhook'
  properties: {
    displayName: 'ElevenLabs Webhook'
    method: 'POST'
    urlTemplate: '/elevenlabs'
    description: 'Webhook endpoint for ElevenLabs integration'
  }
}

// Backend configuration
resource backend 'Microsoft.ApiManagement/service/backends@2023-05-01-preview' = {
  parent: apiManagement
  name: 'aks-backend'
  properties: {
    description: 'AKS backend service'
    url: backendServiceUrl
    protocol: 'http'
  }
}

// Policy to forward requests to backend
resource policy 'Microsoft.ApiManagement/service/apis/operations/policies@2023-05-01-preview' = {
  parent: elevenLabsOperation
  name: 'policy'
  properties: {
    value: '''
<policies>
  <inbound>
    <base />
    <set-backend-service backend-id="aks-backend" />
  </inbound>
  <backend>
    <base />
  </backend>
  <outbound>
    <base />
  </outbound>
  <on-error>
    <base />
  </on-error>
</policies>
'''
  }
}

@description('Gateway URL of the API Management service.')
output gatewayUrl string = apiManagement.properties.gatewayUrl

@description('Management API endpoint URL of the API Management service.')
output managementApiUrl string = apiManagement.properties.managementApiUrl

@description('The webhook endpoint URL')
output webhookUrl string = '${apiManagement.properties.gatewayUrl}/webhooks/elevenlabs'

@description('APIM service name')
output serviceName string = apiManagement.name
