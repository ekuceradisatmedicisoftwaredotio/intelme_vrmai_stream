# Observability IaC (Azure Monitor + Managed Grafana)

This module provisions:
- Azure Monitor Workspace (Managed Prometheus)
- Azure Managed Grafana (Standard)

Outputs:
- `amwId`: AMW resource ID
- `amgId`: Grafana resource ID
- `amgUrl`: Grafana endpoint

## Deploy (group scope)

```bash
az deployment group create \
  -g <rg> \
  -f infra/observability/main.bicep \
  -p location=<region> amwName=<amw> amgName=<amg>
```
