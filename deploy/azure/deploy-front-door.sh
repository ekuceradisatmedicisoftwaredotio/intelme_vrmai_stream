#!/bin/bash

# Deploy Azure Front Door for HTTPS webhook support
set -e

echo "🚀 Deploying Azure Front Door for HTTPS webhook support..."

# Configuration
RESOURCE_GROUP="rmdev-rg"
LOCATION="uaenorth"

# Deploy Front Door
echo "📦 Deploying Front Door..."
az deployment group create \
  --resource-group $RESOURCE_GROUP \
  --template-file front-door.bicep \
  --name deploy-front-door

# Get the HTTPS endpoint
echo "🔍 Getting HTTPS endpoint..."
HTTPS_ENDPOINT=$(az deployment group show \
  --resource-group $RESOURCE_GROUP \
  --name deploy-front-door \
  --query properties.outputs.httpsEndpoint.value \
  --output tsv)

echo "✅ Front Door deployed successfully!"
echo "🌐 HTTPS Endpoint: $HTTPS_ENDPOINT"
echo "🔗 Webhook URL: $HTTPS_ENDPOINT/webhooks/elevenlabs"
echo ""
echo "📝 Update your ElevenLabs webhook configuration with:"
echo "   URL: $HTTPS_ENDPOINT/webhooks/elevenlabs"
echo "   Secret: webhook-secret-d2211b59ae580c8e865adfb026df5be5"
echo ""
echo "✅ Front Door automatically provides HTTPS with Azure-managed certificates!"
echo "🌍 Global CDN with automatic SSL termination"
