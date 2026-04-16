#!/usr/bin/env bash
set -euo pipefail

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
log_info() { echo -e "${GREEN}[INFO]${NC} $*"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $*"; }
log_error() { echo -e "${RED}[ERROR]${NC} $*"; }

# Check Docker
if ! command -v docker &>/dev/null; then
  log_error "Docker not found. Install Docker Desktop first."
  exit 1
fi

if ! docker compose version &>/dev/null; then
  log_error "Docker Compose not found."
  exit 1
fi

log_info "Starting SRE Observability Platform..."
docker compose up -d --build

log_info "Waiting for services to be healthy..."
sleep 15

# Wait for Prometheus
for i in {1..20}; do
  if curl -sf http://localhost:9090/-/healthy &>/dev/null; then
    log_info "✅ Prometheus is healthy"
    break
  fi
  log_info "Waiting for Prometheus... ($i/20)"
  sleep 3
done

# Wait for Grafana
for i in {1..20}; do
  if curl -sf http://localhost:3000/api/health &>/dev/null; then
    log_info "✅ Grafana is healthy"
    break
  fi
  log_info "Waiting for Grafana... ($i/20)"
  sleep 3
done

echo ""
echo -e "${GREEN}✅ SRE Observability Platform is running!${NC}"
echo ""
echo "Access URLs:"
echo "  📊 Grafana:      http://localhost:3000  (admin / admin)"
echo "  🔥 Prometheus:   http://localhost:9090"
echo "  🚨 Alertmanager: http://localhost:9093"
echo "  📋 Kibana:       http://localhost:5601"
echo ""
echo "Microservice APIs:"
echo "  📦 Orders:   http://localhost:8001/orders"
echo "  💳 Payments: http://localhost:8002/payments"
echo "  👤 Users:    http://localhost:8003/users"
echo ""
echo "Run traffic: make generate-traffic"
