# Azure API Management HTTPS Webhook Setup

## Overview

This document describes how to configure Azure API Management (APIM) to provide HTTPS webhook endpoints for ElevenLabs integration.

## Deployment Status

✅ **WORKING HTTPS WEBHOOK ENDPOINT:**
```
https://streamllm-apim-7lt4g42yylppm.azure-api.net/webhooks/elevenlabs
```

## Architecture

```
ElevenLabs → HTTPS → Azure API Management → HTTP → AKS Service (20.174.67.214)
```

- **Frontend**: HTTPS with Microsoft Azure SSL certificate
- **Backend**: HTTP to AKS LoadBalancer service
- **Method**: POST
- **Security**: Webhook signature validation in application

## Deployment Steps

### 1. Automated Deployment (CI/CD)

The following components are deployed automatically via CI/CD:

- ✅ Azure Kubernetes Service (AKS)
- ✅ Application deployment via Helm
- ✅ LoadBalancer service exposure
- ✅ API Management service creation
- ✅ Basic API and operation setup

### 2. Policy Configuration (Now Automated)

✅ **AUTOMATED**: The webhook policy is now configured automatically via Bicep template.

**Previous Manual Step (No Longer Required)**:

#### Configure APIM Operation Policy

1. **Navigate to Azure Portal** → API Management → `streamllm-apim-7lt4g42yylppm`

2. **Go to**: APIs → Webhook API → elevenlabs-webhook operation

3. **Click on "Inbound processing" pencil icon**

4. **Add the following policy**:

```xml
<policies>
  <inbound>
    <base />
    <set-backend-service base-url="http://20.174.67.214" />
    <rewrite-uri template="/webhooks/elevenlabs" />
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
```

5. **Click "Save"**

6. **Wait 1-2 minutes** for policy propagation

### 3. Verification

Test the endpoint:

```bash
curl -X POST https://streamllm-apim-7lt4g42yylppm.azure-api.net/webhooks/elevenlabs \
  -H "Content-Type: application/json" \
  -d '{"test": "webhook", "event_type": "call.ended"}'
```

**Expected Response**: `401 Unauthorized - {"detail":"Missing signature"}`

✅ This confirms the webhook is working (401 is expected due to signature validation)

## Key Configuration Details

### API Management Settings

- **Service Name**: `streamllm-apim-7lt4g42yylppm`
- **SKU**: Developer (No VNet support)
- **Virtual Network Type**: None
- **Subscription Required**: False

### API Configuration

- **API Name**: webhook-api
- **Path**: webhooks
- **Service URL**: http://20.174.67.214
- **Protocols**: HTTPS only

### Operation Configuration

- **Operation ID**: elevenlabs-webhook
- **Method**: POST
- **URL Template**: /elevenlabs
- **Subscription Required**: False

## ElevenLabs Integration

Configure ElevenLabs webhook with:

- **URL**: `https://streamllm-apim-7lt4g42yylppm.azure-api.net/webhooks/elevenlabs`
- **Method**: POST
- **Content-Type**: application/json

## Troubleshooting

### Common Issues

1. **404 Not Found**
   - Check if the policy is properly applied
   - Verify operation exists in APIM
   - Wait for policy propagation (1-2 minutes)

2. **401 Access Denied - Missing subscription key**
   - Ensure `subscription-required` is set to `false` for the API
   - Check webhook-api configuration

3. **Backend connectivity issues**
   - Verify AKS LoadBalancer IP: `kubectl get svc streamllm -n app-dev`
   - Test backend directly: `curl http://20.174.67.214/webhooks/elevenlabs`

### Manual Policy Update via CLI (Alternative)

If Azure Portal is unavailable, the policy can be updated via CLI (requires proper XML escaping):

```bash
# This is complex due to XML escaping - use Azure Portal instead
az rest --method put \
  --url "/subscriptions/{subscription}/resourceGroups/rmdev-rg/providers/Microsoft.ApiManagement/service/streamllm-apim-7lt4g42yylppm/apis/webhook-api/operations/elevenlabs-webhook/policies/policy?api-version=2021-08-01" \
  --body @policy.xml
```

## Security Considerations

1. **HTTPS Termination**: Handled by Azure API Management
2. **Certificate Management**: Automated by Microsoft Azure
3. **Webhook Authentication**: Implemented in the application layer
4. **Rate Limiting**: Can be configured in APIM policies if needed

## Monitoring

- **APIM Analytics**: Available in Azure Portal
- **Application Logs**: Check AKS pod logs
- **LoadBalancer Status**: Monitor via Kubernetes

## Next Steps for Production

1. **Upgrade to Standard/Premium SKU** for production workloads
2. **Configure custom domain** if needed
3. **Add rate limiting policies**
4. **Set up monitoring and alerts**
5. **Configure backup and disaster recovery**

## Developer Notes

- Developer SKU does NOT support VNet integration
- Manual policy configuration is required due to Azure CLI limitations
- Policy changes take 1-2 minutes to propagate
- Always test with expected 401 response (signature validation)
