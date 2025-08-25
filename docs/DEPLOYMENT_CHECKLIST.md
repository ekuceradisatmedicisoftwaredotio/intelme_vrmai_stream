# Deployment Checklist

## 🚀 Automated CI/CD Steps

The following are handled automatically by GitHub Actions:

- ✅ Build and push Docker image to ACR
- ✅ Deploy application to AKS via Helm
- ✅ Wait for LoadBalancer IP assignment
- ✅ Deploy Azure API Management service
- ✅ Create basic API and webhook operation

## ⚠️ Required Manual Steps

### 1. Configure APIM Webhook Policy

**MUST BE DONE AFTER EACH DEPLOYMENT**

1. Go to [Azure Portal](https://portal.azure.com)
2. Navigate to: **API Management** → `streamllm-apim-7lt4g42yylppm`
3. Go to: **APIs** → **Webhook API** → **elevenlabs-webhook** operation
4. Click **"Inbound processing"** pencil icon
5. Add this policy:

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

6. Click **"Save"**
7. Wait 1-2 minutes for propagation

### 2. Verify Deployment

Test the webhook endpoint:

```bash
curl -X POST https://streamllm-apim-7lt4g42yylppm.azure-api.net/webhooks/elevenlabs \
  -H "Content-Type: application/json" \
  -d '{"test": "verification"}'
```

**Expected**: `401 Unauthorized - {"detail":"Missing signature"}`  
✅ This confirms the webhook is working correctly!

## 📋 Pre-Deployment Checklist

- [ ] Azure credentials configured in GitHub Secrets
- [ ] All required secrets in Azure Key Vault
- [ ] Latest code pushed to main branch
- [ ] CI/CD pipeline permissions verified

## 📋 Post-Deployment Checklist

- [ ] CI/CD pipeline completed successfully
- [ ] APIM webhook policy configured manually
- [ ] Webhook endpoint tested and returning 401
- [ ] ElevenLabs webhook URL updated (if needed)
- [ ] Documentation updated with any changes

## 🔗 Quick Links

- **Live Webhook URL**: `https://streamllm-apim-7lt4g42yylppm.azure-api.net/webhooks/elevenlabs`
- **Azure Portal**: [API Management Service](https://portal.azure.com)
- **GitHub Actions**: [CI/CD Pipeline](https://github.com/Medici-AI/intelmevrmai/actions)
- **Full Setup Guide**: [Azure APIM Webhook Setup](./azure-apim-webhook-setup.md)

## ⚡ Emergency Procedures

### If Webhook Stops Working

1. Check AKS service status: `kubectl get svc streamllm -n app-dev`
2. Verify LoadBalancer IP: Should be `20.174.67.214`
3. Re-apply APIM policy (see manual steps above)
4. Test backend directly: `curl http://20.174.67.214/webhooks/elevenlabs`

### If CI/CD Fails

1. Check GitHub Actions logs
2. Verify Azure service principal permissions
3. Check for resource conflicts in Azure
4. Ensure Key Vault secrets are accessible

## 📞 Contact

For issues with this deployment process, refer to:
- Infrastructure documentation: `docs/INFRASTRUCTURE_ARCHITECTURE.md`
- Detailed APIM setup: `docs/azure-apim-webhook-setup.md`
