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

@description('QA WebApp service URL')
param qaWebappServiceUrl string = 'http://74.162.182.223'

@description('Location for all resources.')
param location string = resourceGroup().location

// API Management Service - Developer SKU does NOT support VNet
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
    // Developer SKU only supports None - VNet is NOT supported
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
    subscriptionRequired: false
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

// Backend configuration removed - using direct base-url in policy instead

// Policy to forward requests to backend - uses rewrite-uri to match working manual config
resource policy 'Microsoft.ApiManagement/service/apis/operations/policies@2023-05-01-preview' = {
  parent: elevenLabsOperation
  name: 'policy'
  properties: {
    value: '<policies><inbound><base /><rewrite-uri template="/webhooks/elevenlabs" /></inbound><backend><base /></backend><outbound><base /></outbound><on-error><base /></on-error></policies>'
  }
}

// QA WebApp API - for the test website
resource qaWebappApi 'Microsoft.ApiManagement/service/apis@2023-05-01-preview' = {
  parent: apiManagement
  name: 'qa-webapp'
  properties: {
    displayName: 'QA WebApp'
    description: 'API for QA webapp testing interface'
    protocols: ['https']
    path: 'qa'
    serviceUrl: qaWebappServiceUrl
    subscriptionRequired: false
  }
}

// QA WebApp root operation (GET /)
resource qaWebappRootOperation 'Microsoft.ApiManagement/service/apis/operations@2023-05-01-preview' = {
  parent: qaWebappApi
  name: 'get-root'
  properties: {
    displayName: 'Get QA WebApp Root'
    method: 'GET'
    urlTemplate: '/'
    description: 'Get the main QA webapp interface'
  }
}

// QA WebApp outbound call operation (POST /api/calls/outbound)
resource qaWebappOutboundOperation 'Microsoft.ApiManagement/service/apis/operations@2023-05-01-preview' = {
  parent: qaWebappApi
  name: 'post-outbound'
  properties: {
    displayName: 'Post Outbound Call'
    method: 'POST'
    urlTemplate: '/api/calls/outbound'
    description: 'Initiate an outbound call via ElevenLabs'
  }
}

// QA WebApp catch-all operation for other paths
resource qaWebappCatchAllOperation 'Microsoft.ApiManagement/service/apis/operations@2023-05-01-preview' = {
  parent: qaWebappApi
  name: 'all-paths'
  properties: {
    displayName: 'All QA WebApp Paths'
    method: '*'
    urlTemplate: '/*'
    description: 'Catch-all operation for all other QA webapp paths'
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
