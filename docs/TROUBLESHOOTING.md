# Troubleshooting

## Prometheus Target Down

```bash
# Check targets UI
open http://localhost:9090/targets

# Common fix: check service is running
docker compose ps

# Restart a specific service
docker compose restart order-service

# Check service logs
docker compose logs order-service --tail=50
```

## Grafana — No Data

```bash
# 1. Check datasource connectivity
# Grafana → Configuration → Data Sources → Prometheus → Test

# 2. Check Prometheus has metrics
curl http://localhost:9090/api/v1/query?query=up

# 3. Generate traffic first
make generate-traffic

# 4. Check time range in Grafana (set to "Last 15 minutes")
```

## Alertmanager Not Sending Alerts

```bash
# Check Alertmanager config
curl http://localhost:9093/api/v2/status

# Check active alerts
curl http://localhost:9093/api/v2/alerts

# Verify alertmanager config syntax
docker compose exec alertmanager \
  amtool check-config /etc/alertmanager/alertmanager.yml

# Trigger a test alert
curl -XPOST http://localhost:9093/api/v2/alerts \
  -H "Content-Type: application/json" \
  -d '[{"labels":{"alertname":"TestAlert","severity":"warning"},"annotations":{"summary":"Test"}}]'
```

## Loki — Log Gaps

```bash
# Check Loki is running
curl http://localhost:3100/ready

# Check Promtail is sending logs
docker compose logs promtail --tail=20

# Query recent logs via API
curl "http://localhost:3100/loki/api/v1/query_range" \
  --data-urlencode 'query={service="order-service"}' \
  --data-urlencode 'start=1h' \
  --data-urlencode 'limit=5'
```

## Elasticsearch Not Starting

```bash
# Check vm.max_map_count (Linux only)
sudo sysctl -w vm.max_map_count=262144

# macOS Docker Desktop — increase memory to 4GB+
# Docker Desktop → Settings → Resources → Memory

# Check Elasticsearch logs
docker compose logs elasticsearch --tail=30
```

## Recording Rules Not Working

```bash
# Validate rule files
docker run --rm \
  -v $(pwd)/monitoring/prometheus:/prometheus \
  prom/prometheus:v2.47.0 \
  promtool check rules /prometheus/recording-rules/slo-rules.yaml

# Check rules are loaded
curl http://localhost:9090/api/v1/rules | jq '.data.groups[].name'

# Reload Prometheus config without restart
curl -X POST http://localhost:9090/-/reload
```
