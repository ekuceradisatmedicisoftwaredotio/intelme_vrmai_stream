# Infrastructure Architecture & Dependencies

## 🏗️ **System Overview**

This document outlines the infrastructure architecture for the StreamLLM ElevenLabs integration, including deployment dependencies and component interactions.

## 🔗 **Component Dependencies**

### **1. Azure Resources Hierarchy**
```
Resource Group (rmdev-rg)
├── Azure Container Registry (ACR)
├── Azure Kubernetes Service (AKS)
├── Key Vault (Secrets)
├── Application Gateway (HTTPS)
└── Virtual Network (VNet)
```

### **2. Deployment Order & Dependencies**
```
1. ACR Build & Push ✅
   ↓
2. AKS Deployment ✅
   ↓
3. Wait for LoadBalancer IP ⏳
   ↓
4. Application Gateway Deployment ✅
   ↓
5. Backend Pool Update ✅
   ↓
6. Connectivity Testing ✅
   ↓
7. Documentation Update ✅
```

## 🚀 **Detailed Deployment Flow**

### **Phase 1: Container & AKS Setup**
- **ACR Build**: Build and push Docker image
- **AKS Deploy**: Deploy application using Helm
- **LoadBalancer Wait**: Wait for external IP assignment

### **Phase 2: HTTPS Infrastructure**
- **API Management**: Deploy with dynamic backend service URL
- **API Configuration**: Automatic webhook endpoint setup
- **HTTPS Ready**: Built-in SSL termination

### **Phase 3: Integration & Documentation**
- **Webhook URLs**: Update with HTTPS endpoints
- **Documentation**: Commit changes to repository

## 🔧 **Key Infrastructure Components**

### **Azure API Management (APIM)**
- **Purpose**: HTTPS termination and API management for webhooks
- **Backend**: AKS LoadBalancer URL (dynamic)
- **SSL**: Built-in HTTPS with automatic certificate management
- **API**: Dedicated webhook endpoint for ElevenLabs integration
- **Benefits**: No complex routing rules, built-in HTTPS, simpler deployment

### **AKS LoadBalancer**
- **Type**: Azure Load Balancer (Standard)
- **IP Assignment**: Dynamic from Azure
- **Backend**: Kubernetes pods
- **Health Checks**: TCP port 80

### **Virtual Network**
- **Address Space**: 10.0.0.0/16
- **Subnet**: 10.0.1.0/24 (apim-subnet)
- **Purpose**: Isolate API Management service

## 🚨 **Critical Dependencies**

### **1. LoadBalancer IP Dependency**
```bash
# Application Gateway MUST wait for AKS LoadBalancer IP
BACKEND_IP=$(kubectl -n app-dev get svc streamllm -o jsonpath='{.status.loadBalancer.ingress[0].ip}')
```

### **2. Resource ID References**
```bicep
// Use resourceId() instead of self-references
id: resourceId('Microsoft.Network/applicationGateways/frontendIPConfigurations', appGateway.name, 'frontendIPConfig')
```

### **3. Backend Pool Configuration**
```bash
# Update backend pool after Application Gateway deployment
az network application-gateway address-pool update \
  --gateway-name "$APP_GATEWAY_NAME" \
  --name backendPool \
  --servers "$BACKEND_IP"
```

## 🔍 **Troubleshooting**

### **Common Issues**
1. **BCP079 Errors**: Circular references in Bicep
2. **Backend Pool Empty**: LoadBalancer IP not assigned yet
3. **Connectivity Failures**: Application Gateway not ready

### **Debug Commands**
```bash
# Check AKS LoadBalancer status
kubectl -n app-dev get svc streamllm -o wide

# Verify Application Gateway backend pool
az network application-gateway address-pool show \
  --resource-group rmdev-rg \
  --gateway-name streamllm-https-gateway \
  --name backendPool

# Test connectivity
curl -k -I https://your-app-gateway-ip
```

## 📊 **Monitoring & Health Checks**

### **Application Gateway Health**
- **Backend Health**: TCP port 80
- **SSL Certificate**: Valid HTTPS termination
- **Routing Rules**: HTTP → HTTPS redirect

### **AKS Health**
- **Pod Status**: All pods running
- **Service Status**: LoadBalancer external IP assigned
- **Network Policy**: Allow inbound traffic

## 🔐 **Security Considerations**

### **SSL/TLS**
- **Current**: Self-signed certificate (testing)
- **Production**: Use Azure Key Vault certificates
- **Protocol**: TLS 1.2+ enforced

### **Network Security**
- **VNet Isolation**: Application Gateway in dedicated subnet
- **NSG Rules**: Restrict access to necessary ports
- **Private Endpoints**: Consider for production

## ⚠️ **Manual Configuration Required**

**CRITICAL**: After CI/CD deployment, manual configuration is required:

### **API Management Policy Configuration**
1. Navigate to Azure Portal → API Management → `streamllm-apim-7lt4g42yylppm`
2. Configure operation policy for webhook routing
3. **Full details**: See [Azure APIM Webhook Setup Guide](./azure-apim-webhook-setup.md)

This step is **REQUIRED** for the webhook endpoint to function properly.

## 🚀 **Next Steps for Production**

1. **APIM SKU Upgrade**: Move from Developer to Standard/Premium SKU
2. **SSL Certificates**: Configure custom domain and certificates
3. **Monitoring**: Add Azure Monitor and Application Insights
4. **Rate Limiting**: Configure API rate limiting policies
5. **Backup**: Implement disaster recovery procedures
6. **Compliance**: Add security and compliance monitoring

## 📝 **Configuration Files**

- **Bicep**: `deploy/azure/simple-https.bicep`
- **Helm**: `deploy/helm/values-dev.yaml`
- **CI/CD**: `.github/workflows/ci.yml`
- **Secrets**: Azure Key Vault integration

---

*Last updated: $(date)*
*Architecture version: 1.0*
