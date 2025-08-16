#!/usr/bin/env bash
set -euo pipefail

# Grant Key Vault Secrets User to a service principal and verify secret access.
# Usage:
#   AZ_SUBSCRIPTION_ID=<sub> \
#   AZ_RESOURCE_GROUP=<rg> \
#   KV_NAME=<kv-name> \
#   SP_APP_ID=<app-id> \
#   ./scripts/grant_kv_access.sh

require() { if [ -z "${!1:-}" ]; then echo "Missing env var: $1" >&2; exit 1; fi; }

require AZ_SUBSCRIPTION_ID
require AZ_RESOURCE_GROUP
require KV_NAME
require SP_APP_ID

echo "Setting subscription..."
az account set --subscription "$AZ_SUBSCRIPTION_ID"

echo "Resolving resource IDs..."
KV_ID=$(az keyvault show -n "$KV_NAME" --query id -o tsv)
if [ -z "$KV_ID" ]; then echo "Key Vault $KV_NAME not found" >&2; exit 1; fi

echo "Assigning role 'Key Vault Secrets User' to SP $SP_APP_ID on $KV_ID ..."
az role assignment create --assignee "$SP_APP_ID" --role "Key Vault Secrets User" --scope "$KV_ID" >/dev/null || true

echo "(Optional) For access-policy based KV enablement"
echo "If RBAC is disabled on the vault, uncomment the next line:"
echo "# az keyvault set-policy -n $KV_NAME --spn $SP_APP_ID --secret-permissions get list"

echo "Verifying access by listing secret properties (should not print values)..."
az keyvault secret list --vault-name "$KV_NAME" -o table || true

echo "Done. Ensure your CI service principal APP_ID is $SP_APP_ID."

