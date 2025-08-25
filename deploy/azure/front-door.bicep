@description('Name of the Front Door')
param frontDoorName string = 'streamllm-frontdoor'

@description('Backend IP address')
param backendIpAddress string = '40.120.115.196'

// Front Door
resource frontDoor 'Microsoft.Network/frontDoors@2021-06-01' = {
  name: frontDoorName
  location: 'global'
  properties: {
    routingRules: [
      {
        name: 'webhookRoutingRule'
        properties: {
          frontendEndpoints: [
            resourceId('Microsoft.Network/frontDoors/frontendEndpoints', frontDoorName, 'webhookFrontend')
          ]
          acceptedProtocols: [
            'Http'
            'Https'
          ]
          patternsToMatch: [
            '/webhooks/*'
          ]
          routeConfiguration: {
            '@odata.type': '#Microsoft.Azure.FrontDoor.Models.FrontdoorForwardingConfiguration'
            backendPool: {
              id: resourceId('Microsoft.Network/frontDoors/backendPools', frontDoorName, 'webhookBackendPool')
            }
          }
        }
      }
      {
        name: 'defaultRoutingRule'
        properties: {
          frontendEndpoints: [
            resourceId('Microsoft.Network/frontDoors/frontendEndpoints', frontDoorName, 'defaultFrontend')
          ]
          acceptedProtocols: [
            'Http'
            'Https'
          ]
          patternsToMatch: [
            '/*'
          ]
          routeConfiguration: {
            '@odata.type': '#Microsoft.Azure.FrontDoor.Models.FrontdoorForwardingConfiguration'
            backendPool: {
              id: resourceId('Microsoft.Network/frontDoors/backendPools', frontDoorName, 'defaultBackendPool')
            }
          }
        }
      }
    ]
    backendPools: [
      {
        name: 'webhookBackendPool'
        properties: {
          backends: [
            {
              address: backendIpAddress
              httpPort: 80
              httpsPort: 443
            }
          ]
          loadBalancingSettings: {
            id: resourceId('Microsoft.Network/frontDoors/loadBalancingSettings', frontDoorName, 'webhookLoadBalancingSettings')
          }
          healthProbeSettings: {
            id: resourceId('Microsoft.Network/frontDoors/healthProbeSettings', frontDoorName, 'webhookHealthProbeSettings')
          }
        }
      }
      {
        name: 'defaultBackendPool'
        properties: {
          backends: [
            {
              address: backendIpAddress
              httpPort: 80
              httpsPort: 443
            }
          ]
          loadBalancingSettings: {
            id: resourceId('Microsoft.Network/frontDoors/loadBalancingSettings', frontDoorName, 'defaultLoadBalancingSettings')
          }
          healthProbeSettings: {
            id: resourceId('Microsoft.Network/frontDoors/healthProbeSettings', frontDoorName, 'defaultHealthProbeSettings')
          }
        }
      }
    ]
    frontendEndpoints: [
      {
        name: 'webhookFrontend'
        properties: {
          hostName: '${frontDoorName}.azurefd.net'
          sessionAffinityEnabledState: 'Disabled'
        }
      }
      {
        name: 'defaultFrontend'
        properties: {
          hostName: '${frontDoorName}.azurefd.net'
          sessionAffinityEnabledState: 'Disabled'
        }
      }
    ]
    loadBalancingSettings: [
      {
        name: 'webhookLoadBalancingSettings'
        properties: {
          sampleSize: 4
          successfulSamplesRequired: 2
          additionalLatencyMilliseconds: 0
        }
      }
      {
        name: 'defaultLoadBalancingSettings'
        properties: {
          sampleSize: 4
          successfulSamplesRequired: 2
          additionalLatencyMilliseconds: 0
        }
      }
    ]
    healthProbeSettings: [
      {
        name: 'webhookHealthProbeSettings'
        properties: {
          path: '/health'
          protocol: 'Http'
          intervalInSeconds: 30
        }
      }
      {
        name: 'defaultHealthProbeSettings'
        properties: {
          path: '/health'
          protocol: 'Http'
          intervalInSeconds: 30
        }
      }
    ]
  }
}

// Output the HTTPS endpoint
output httpsEndpoint string = 'https://${frontDoor.properties.frontendEndpoints[0].properties.hostName}'
output frontDoorHostName string = frontDoor.properties.frontendEndpoints[0].properties.hostName
