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

// Application Gateway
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
    httpListeners: [
      {
        name: 'httpListener'
        properties: {
          frontendIPConfiguration: {
            id: resourceId('Microsoft.Network/applicationGateways/frontendIPConfigurations', appGateway.name, 'frontendIPConfig')
          }
          frontendPort: {
            id: resourceId('Microsoft.Network/applicationGateways/frontendPorts', appGateway.name, 'httpPort')
          }
          protocol: 'Http'
        }
      }
      {
        name: 'httpsListener'
        properties: {
          frontendIPConfiguration: {
            id: resourceId('Microsoft.Network/applicationGateways/frontendIPConfigurations', appGateway.name, 'frontendIPConfig')
          }
          frontendPort: {
            id: resourceId('Microsoft.Network/applicationGateways/frontendPorts', appGateway.name, 'httpsPort')
          }
          protocol: 'Https'
          sslCertificate: {
            id: resourceId('Microsoft.Network/applicationGateways/sslCertificates', appGateway.name, 'ssl-cert')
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
            id: resourceId('Microsoft.Network/applicationGateways/httpListeners', appGateway.name, 'httpListener')
          }
          backendAddressPool: {
            id: resourceId('Microsoft.Network/applicationGateways/backendAddressPools', appGateway.name, 'backendPool')
          }
          backendHttpSettings: {
            id: resourceId('Microsoft.Network/applicationGateways/backendHttpSettingsCollection', appGateway.name, 'httpSettings')
          }
          priority: 100
        }
      }
      {
        name: 'httpsRule'
        properties: {
          ruleType: 'Basic'
          httpListener: {
            id: resourceId('Microsoft.Network/applicationGateways/httpListeners', appGateway.name, 'httpsListener')
          }
          backendAddressPool: {
            id: resourceId('Microsoft.Network/applicationGateways/backendAddressPools', appGateway.name, 'backendPool')
          }
          backendHttpSettings: {
            id: resourceId('Microsoft.Network/applicationGateways/backendHttpSettingsCollection', appGateway.name, 'httpSettings')
          }
          priority: 200
        }
      }
    ]
  }
}

// SSL Certificate (self-signed for testing)
resource sslCertificate 'Microsoft.Network/applicationGateways/sslCertificates@2023-09-01' = {
  parent: appGateway
  name: 'ssl-cert'
  properties: {
    data: base64('MIIDXTCCAkWgAwIBAgIJAKoK/OvH8TqTMA0GCSqGSIb3DQEBCwUAMEUxCzAJBgNVBAYTAkFVMRMwEQYDVQQIDApTb21lLVN0YXRlMSEwHwYDVQQKDBhJbnRlcm5ldCBXaWRnaXRzIFB0eSBMdGQwHhcNMTYwMzE2MTI1NzQ5WhcNMTcwMzE2MTI1NzQ5WjBFMQswCQYDVQQGEwJBVTETMBEGA1UECAwKU29tZS1TdGF0ZTEhMB8GA1UECgwYSW50ZXJuZXQgV2lkZ2l0cyBQdHkgTHRkMIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAvL9JE3RjTQjPcGNWlN+cL3K3IjmgWVHwK8VaX8bJ2Pq1lfXL2rJAnd0dP3hwKuWbyPkpqq8Xz3mkABmHxcMVFjI4jUaZxnwqKjBHG6mikmmU2iqMR2ejna08WSk5IB2Eb9bSgP58Tosfs6/cHTPU1Nk9ubm2U+JLAzVZpsVhtCr2uioonW+UQEGXOY2p2u3ZfkXlq6t9gBSqvyqaS4k6bUaLpFVALDQQ6feqd0VT+saRftxuW6i345VT96MFmIfm5VLi5kXCAw9CqxGiPLoVKbyYENQyWYci0cCimQT2y0HqdjMKZ3PlcD0L317Y7BZf2AeqKa1aaZfHZCKwIDAQABo1AwTjAdBgNVHQ4EFgQUu1J8H2z6Tl9m25ZJCwQUFJMJMXwwHwYDVR0jBBgwFoAUu1J8H2z6Tl9m25ZJCwQUFJMJMXwwDAYDVR0TBAUwAwEB/zANBgkqhkiG9w0BAQsFAAOCAQEAf3KPmddX3rr1bwM5nqa5lhmZlzLp0a+WTmrbRlTfz3Xl3Ttq3CWa5VJ+UPwuo+lsQWyPBxTdbJ1F4YtO9R2X3AckxIvSjmLfOiFAfpf3E6Co8DbqTJw4at6R4WjDM4uaY98NDll7GXksGg5jJhUi/2VaH4dDm8Rmyz5HVG+QTq3HfJknyu7aDkP5gl0bQRW8M9XmPrLG/2HUPFbf7Yq4YmHtTP2X0Ef3q1qMu2NkSxwQ+4A==')
    password: ''
  }
}

// Output the HTTPS endpoint
output httpsEndpoint string = 'https://${publicIp.properties.dnsSettings.fqdn}'
output publicIpAddress string = publicIp.properties.ipAddress
output appGatewayName string = appGateway.name
