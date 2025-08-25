#!/bin/bash

# Deploy Azure Application Gateway for HTTPS webhook support
set -e

echo "🚀 Deploying Azure Application Gateway for HTTPS webhook support..."

# Configuration
RESOURCE_GROUP="rmdev-rg"
LOCATION="uaenorth"
AKS_CLUSTER_NAME="rmdev"
AKS_RESOURCE_GROUP="MC_rmdev-rg_rmdev-aks_uaenorth"

# Deploy Application Gateway
echo "📦 Deploying Application Gateway..."
az deployment group create \
  --resource-group $RESOURCE_GROUP \
  --template-file app-gateway.bicep \
  --parameters \
    resourceGroupName=$RESOURCE_GROUP \
    location=$LOCATION \
    aksClusterName=$AKS_CLUSTER_NAME \
    aksResourceGroupName=$AKS_RESOURCE_GROUP

# Get the HTTPS endpoint
echo "🔍 Getting HTTPS endpoint..."
HTTPS_ENDPOINT=$(az deployment group show \
  --resource-group $RESOURCE_GROUP \
  --name deploy-app-gateway \
  --query properties.outputs.httpsEndpoint.value \
  --output tsv)

echo "✅ Application Gateway deployed successfully!"
echo "🌐 HTTPS Endpoint: $HTTPS_ENDPOINT"
echo "🔗 Webhook URL: $HTTPS_ENDPOINT/webhooks/elevenlabs"
echo ""
echo "📝 Update your ElevenLabs webhook configuration with:"
echo "   URL: $HTTPS_ENDPOINT/webhooks/elevenlabs"
echo "   Secret: webhook-secret-d2211b59ae580c8e865adfb026df5be5"
echo ""
echo "⚠️  Note: This uses a self-signed certificate for testing."
echo "   For production, replace with a proper SSL certificate."
