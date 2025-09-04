#!/usr/bin/env bash
set -euo pipefail

: "${RG_NAME:?Set RG_NAME}"
: "${APIM_NAME:?Set APIM_NAME}"

API_NAME="qa-webapp"
API_PATH="qa"
OPERATION_NAME="webhooks-elevenlabs"
OPERATION_METHOD="POST"
OPERATION_URL_TEMPLATE="/webhooks/elevenlabs"

# Set backend service URL to current LoadBalancer IP
if [[ -z "${BACKEND_URL:-}" ]]; then
  echo "BACKEND_URL not provided; attempting to resolve from AKS service..."
  : "${NAMESPACE:?Set NAMESPACE}"
  : "${CHART_RELEASE:?Set CHART_RELEASE}"
  LB_IP=$(kubectl -n "$NAMESPACE" get svc "$CHART_RELEASE" -o jsonpath='{.status.loadBalancer.ingress[0].ip}')
  BACKEND_URL="http://$LB_IP"
fi
echo "Using backend URL: $BACKEND_URL"

echo "Ensuring API exists..."
az apim api create --resource-group "$RG_NAME" --service-name "$APIM_NAME" \
  --api-id "$API_NAME" --path "$API_PATH" --display-name "QA WebApp" \
  --protocols https --service-url "$BACKEND_URL" --subscription-required false || true

echo "Applying API-level policy..."
az apim api policy update --resource-group "$RG_NAME" --service-name "$APIM_NAME" \
  --api-id "$API_NAME" --format xml --value @deploy/apim/qa-api-policy.xml

echo "Ensuring webhook operation exists..."
az apim api operation create --resource-group "$RG_NAME" --service-name "$APIM_NAME" \
  --api-id "$API_NAME" --url-template "$OPERATION_URL_TEMPLATE" --display-name "ElevenLabs Webhook" \
  --method "$OPERATION_METHOD" || true

echo "Applying operation policy..."
az apim api operation policy update --resource-group "$RG_NAME" --service-name "$APIM_NAME" \
  --api-id "$API_NAME" --operation-id "$OPERATION_METHOD $OPERATION_URL_TEMPLATE" \
  --format xml --value @deploy/apim/qa-webhook-operation-policy.xml

echo "APIM policy sync complete."


