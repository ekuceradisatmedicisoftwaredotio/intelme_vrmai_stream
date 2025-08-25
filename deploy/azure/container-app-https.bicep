// Simple Azure Container Apps deployment with built-in HTTPS
// This is much simpler than API Management and provides immediate HTTPS

@description('Name of the container app')
param containerAppName string = 'streamllm-webhook-${uniqueString(resourceGroup().id)}'

@description('Name of the container app environment')
param environmentName string = 'streamllm-env-${uniqueString(resourceGroup().id)}'

@description('Container image to deploy')
param containerImage string

@description('Location for all resources')
param location string = resourceGroup().location

// Container Apps Environment
resource environment 'Microsoft.App/managedEnvironments@2023-05-01' = {
  name: environmentName
  location: location
  properties: {}
}

// Container App
resource containerApp 'Microsoft.App/containerApps@2023-05-01' = {
  name: containerAppName
  location: location
  properties: {
    managedEnvironmentId: environment.id
    configuration: {
      ingress: {
        external: true
        targetPort: 8000
        allowInsecure: false  // Forces HTTPS
        traffic: [
          {
            weight: 100
            latestRevision: true
          }
        ]
      }
    }
    template: {
      containers: [
        {
          name: 'streamllm'
          image: containerImage
          resources: {
            cpu: json('0.5')
            memory: '1Gi'
          }
          env: [
            {
              name: 'PORT'
              value: '8000'
            }
          ]
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 3
      }
    }
  }
}

@description('The HTTPS URL of the container app')
output httpsUrl string = 'https://${containerApp.properties.configuration.ingress.fqdn}'

@description('The webhook endpoint URL')
output webhookUrl string = 'https://${containerApp.properties.configuration.ingress.fqdn}/webhooks/elevenlabs'

@description('Container app name')
output containerAppName string = containerApp.name
