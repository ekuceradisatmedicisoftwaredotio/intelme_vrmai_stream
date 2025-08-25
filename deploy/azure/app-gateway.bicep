@description('Name of the Application Gateway')
param appGatewayName string = 'streamllm-appgateway'

@description('Resource group name')
param resourceGroupName string

@description('Location for all resources')
param location string = resourceGroup().location

@description('AKS cluster name')
param aksClusterName string

@description('AKS resource group name')
param aksResourceGroupName string

@description('Public IP address for the Application Gateway')
param publicIpAddressName string = 'streamllm-appgateway-ip'

@description('VNet name for the Application Gateway')
param vnetName string = 'streamllm-appgateway-vnet'

@description('Subnet name for the Application Gateway')
param subnetName string = 'appgateway-subnet'

// Virtual Network
resource vnet 'Microsoft.Network/virtualNetworks@2023-09-01' = {
  name: vnetName
  location: location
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
  name: publicIpAddressName
  location: location
  sku: {
    name: 'Standard'
  }
  properties: {
    publicIPAllocationMethod: 'Static'
    dnsSettings: {
      domainNameLabel: 'streamllm-webhook'
    }
  }
}

// Application Gateway
resource appGateway 'Microsoft.Network/applicationGateways@2023-09-01' = {
  name: appGatewayName
  location: location
  properties: {
    sku: {
      name: 'Standard_v2'
      tier: 'Standard_v2'
      capacity: 2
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
      {
        name: 'httpsPort'
        properties: {
          port: 443
        }
      }
    ]
    backendAddressPools: [
      {
        name: 'backendPool'
        properties: {
          backendAddresses: [
            {
              ipAddress: '40.120.115.196'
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
    httpListeners: [
      {
        name: 'httpListener'
        properties: {
          frontendIPConfiguration: {
            id: appGateway.properties.frontendIPConfigurations[0].id
          }
          frontendPort: {
            id: appGateway.properties.frontendPorts[0].id
          }
          protocol: 'Http'
        }
      }
      {
        name: 'httpsListener'
        properties: {
          frontendIPConfiguration: {
            id: appGateway.properties.frontendIPConfigurations[0].id
          }
          frontendPort: {
            id: appGateway.properties.frontendPorts[1].id
          }
          protocol: 'Https'
          sslCertificate: {
            id: resourceId('Microsoft.Network/applicationGateways/sslCertificates', appGatewayName, 'streamllm-ssl-cert')
          }
        }
      }
    ]
    requestRoutingRules: [
      {
        name: 'httpRule'
        properties: {
          ruleType: 'Basic'
          httpListener: {
            id: appGateway.properties.httpListeners[0].id
          }
          backendAddressPool: {
            id: appGateway.properties.backendAddressPools[0].id
          }
          backendHttpSettings: {
            id: appGateway.properties.backendHttpSettingsCollection[0].id
          }
          priority: 100
        }
      }
      {
        name: 'httpsRule'
        properties: {
          ruleType: 'Basic'
          httpListener: {
            id: appGateway.properties.httpListeners[1].id
          }
          backendAddressPool: {
            id: appGateway.properties.backendAddressPools[0].id
          }
          backendHttpSettings: {
            id: appGateway.properties.backendHttpSettingsCollection[0].id
          }
          priority: 200
        }
      }
    ]
  }
}

// SSL Certificate (self-signed for testing, replace with proper cert for production)
resource sslCertificate 'Microsoft.Network/applicationGateways/sslCertificates@2023-09-01' = {
  parent: appGateway
  name: 'streamllm-ssl-cert'
  properties: {
    data: base64('MIIDXTCCAkWgAwIBAgIJAKoK/OvH8TqTMA0GCSqGSIb3DQEBCwUAMEUxCzAJBgNVBAYTAkFVMRMwEQYDVQQIDApTb21lLVN0YXRlMSEwHwYDVQQKDBhJbnRlcm5ldCBXaWRnaXRzIFB0eSBMdGQwHhcNMTYwMzE2MTI1NzQ5WhcNMTcwMzE2MTI1NzQ5WjBFMQswCQYDVQQGEwJBVTETMBEGA1UECAwKU29tZS1TdGF0ZTEhMB8GA1UECgwYSW50ZXJuZXQgV2lkZ2l0cyBQdHkgTHRkMIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAvL9JE3RjTQjPcGNWlN+cL3K3IjmgWVHwK8VaX8bJ2Pq1lfXL2rJAnd0dP3hwKuWbyPkpqq8Xz3mkABmHxcMVFjI4jUaZxnwqKjBHG6mikmmU2iqMR2ejna08WSk5IB2Eb9bSgP58Tosfs6/cHTPU1Nk9ubm2U+JLAzVZpsVhtCr2uioonW+UQEGXOY2p2u3ZfkXlq6t9gBSqvyqaS4k6bUaLpFVALDQQ6feqd0VT+saRftxuW6i345VT96MFmIfm5VLi5kXCAw9CqxGiPLoVKbyYENQyWYci0cCimQT2y0HqdjMKZ3PlcD0L317Y7BZf2AeqKa1aaZfHZCKwIDAQABo1AwTjAdBgNVHQ4EFgQUu1J8H2z6Tl9m25ZJCwQUFJMJMXwwHwYDVR0jBBgwFoAUu1J8H2z6Tl9m25ZJCwQUFJMJMXwwDAYDVR0TBAUwAwEB/zANBgkqhkiG9w0BAQsFAAOCAQEAf3KPmddX3rr1bwM5nqa5lhmZlzLp0a+WTmrbRlTfz3Xl3Ttq3CWa5VJ+UPwuo+lsQWyPBxTdbJ1F4YtO9R2X3AckxIvSjmLfOiFAfpf3E6Co8DbqTJw4at6R4WjDM4uaY98NDll7GXksGg5jJhUi/2VaH4dDm8Rmyz5HVG+QTq3HfJknyu7aDkP5gl0bQRW8M9XmPrLG/2HUPFbf7Yq4YmHtTP2X0Ef3q1qMu2NkSxwQ+4A==')
    password: ''
  }
}

// Output the HTTPS endpoint
output httpsEndpoint string = 'https://${publicIp.properties.dnsSettings.fqdn}'
output publicIpAddress string = publicIp.properties.ipAddress
