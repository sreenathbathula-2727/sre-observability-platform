# Getting Started

## Prerequisites

- Docker Desktop 24+
- Docker Compose v2
- `make` (macOS: included with Xcode tools)
- curl (for traffic generation)

## Local Setup (Docker Compose)

```bash
# Clone the repo
git clone https://github.com/SreenathBathula/sre-observability-platform.git
cd sre-observability-platform

# Start everything
make up

# Generate traffic so dashboards have data
make generate-traffic
```

After 30–60 seconds, open:

| Service | URL | Credentials |
|---------|-----|-------------|
| Grafana | http://localhost:3000 | admin / admin |
| Prometheus | http://localhost:9090 | — |
| Alertmanager | http://localhost:9093 | — |
| Kibana | http://localhost:5601 | — |

## Import Grafana Dashboards

Dashboards auto-provision from `monitoring/grafana/dashboards/`. If not visible:

1. Open Grafana → Dashboards → Browse
2. Look in the `SRE` folder
3. Or: Dashboards → Import → paste JSON from `monitoring/grafana/dashboards/`

## Kubernetes Deployment

```bash
# Deploy to dev cluster (assumes kubectl is configured)
make deploy-k8s

# Port-forward
make port-forward
```

## Validate Prometheus Rules

```bash
make validate-rules
```

## Running Tests

```bash
make test
```

## Viewing SLO Status

In Grafana, open the **SLO Dashboard**. Key panels:

- **Error Budget Remaining** — how much budget is left this month
- **Burn Rate (1h)** — current burn rate (>14.4 = page immediately)
- **Availability** — rolling success rate
- **P99 Latency** — compared to SLO threshold (500ms for payment-service)
