# Architecture

## SRE Observability Stack

```
┌──────────────────────────────────────────────────────────────────────┐
│                     Google SRE Observability Pyramid                  │
│                                                                        │
│                          ┌─────────┐                                  │
│                          │  SLOs   │  ← Error budget, burn rate       │
│                        ┌─┴─────────┴─┐                               │
│                        │  Alerting   │  ← Multi-burn-rate (Ch.5)     │
│                      ┌─┴─────────────┴─┐                             │
│                      │   Dashboards    │  ← Grafana + Datadog         │
│                    ┌─┴─────────────────┴─┐                           │
│                    │   Metrics + Logs    │  ← Prometheus + Loki/ELK  │
│                  ┌─┴─────────────────────┴─┐                         │
│                  │    Instrumentation      │  ← prometheus_client     │
│                  └─────────────────────────┘                         │
└──────────────────────────────────────────────────────────────────────┘
```

## Metrics Pipeline

```
Flask Services
  └── prometheus_client (Counter, Histogram, Gauge)
        └── /metrics endpoint
              └── Prometheus scrapes every 10s
                    ├── Recording Rules (pre-compute SLO windows)
                    ├── Alert Rules (multi-burn-rate)
                    └── Grafana queries
```

## Multi-Burn-Rate Alerting (Google SRE Book Chapter 5)

For a 99.9% SLO (0.1% error budget = 43.8 min/month):

```
Error Rate × Burn Rate = Budget Consumed Per Hour

Fast Burn (page immediately):
  burn_rate = 14.4x → 1h window
  → consuming 2% of monthly budget in 1 hour

Medium Burn (page, less urgent):
  burn_rate = 6x → 6h window
  → consuming 5% of monthly budget in 6 hours

Slow Burn (create ticket):
  burn_rate = 3x → 3-day window
  → consuming 10% over 3 days

Multi-window requirement (reduces false positives):
  Alert fires only when BOTH windows show burn:
  - 1h window AND 5m window both exceed threshold
  - 6h window AND 30m window both exceed threshold
```

## Log Architecture

```
Application stdout (JSON) → Promtail → Loki → Grafana (LogQL)
                          → Logstash → Elasticsearch → Kibana

Log schema (all services):
{
  "timestamp": "2024-01-15T10:30:00Z",
  "level": "INFO",
  "service": "order-service",
  "message": "Order created",
  "trace_id": "abc-123",
  "order_id": "xyz-456",
  "duration_ms": 142
}
```

## Alerting Flow

```
Alert fires in Prometheus
      │
      ▼
Alertmanager receives alert
      │
      ├── severity=critical → PagerDuty (immediate page)
      │                     → Slack #devops-critical
      │
      ├── severity=warning  → Slack #devops-warnings (4h repeat)
      │
      └── severity=info     → Email (24h repeat, create ticket)

Inhibition rules:
  critical suppresses warning for same service
  ClusterDown suppresses all non-critical alerts
```
