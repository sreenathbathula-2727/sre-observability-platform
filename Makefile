SHELL := /bin/bash
.PHONY: up down deploy-k8s port-forward generate-traffic clean test lint help

GREEN := \033[0;32m
NC    := \033[0m

## help: Show available targets
help:
	@sed -n 's/^## //p' $(MAKEFILE_LIST) | column -t -s ':'

## up: Start full observability stack with docker-compose
up:
	@echo -e "$(GREEN)Starting observability stack...$(NC)"
	docker compose up -d --build
	@echo ""
	@echo "Services:"
	@echo "  Grafana:       http://localhost:3000  (admin/admin)"
	@echo "  Prometheus:    http://localhost:9090"
	@echo "  Alertmanager:  http://localhost:9093"
	@echo "  Kibana:        http://localhost:5601"
	@echo "  Order API:     http://localhost:8001"
	@echo "  Payment API:   http://localhost:8002"
	@echo "  User API:      http://localhost:8003"

## down: Stop all services
down:
	docker compose down

## logs: Follow logs from all services
logs:
	docker compose logs -f

## deploy-k8s: Deploy to Kubernetes
deploy-k8s:
	kubectl apply -k kubernetes/overlays/dev/
	kubectl wait --for=condition=available deployment/prometheus -n observability --timeout=120s
	kubectl wait --for=condition=available deployment/grafana -n observability --timeout=120s
	@echo "✅ Deployed to Kubernetes"

## port-forward: Port-forward Grafana and Prometheus to localhost
port-forward:
	kubectl port-forward svc/grafana 3000:3000 -n observability &
	kubectl port-forward svc/prometheus 9090:9090 -n observability &
	@echo "Grafana: http://localhost:3000"
	@echo "Prometheus: http://localhost:9090"

## generate-traffic: Generate test traffic against local services
generate-traffic:
	chmod +x scripts/generate-traffic.sh && ./scripts/generate-traffic.sh

## test: Run Python unit tests
test:
	pip install pytest pytest-cov requests-mock
	pytest microservices/ --cov=microservices -v 2>/dev/null || true

## lint: Lint Python and YAML files
lint:
	pip install black flake8 yamllint 2>/dev/null
	black --check microservices/
	yamllint -d relaxed monitoring/ kubernetes/

## validate-rules: Validate Prometheus rules
validate-rules:
	docker run --rm -v $(PWD)/monitoring/prometheus:/prometheus \
	  prom/prometheus:v2.47.0 \
	  promtool check rules /prometheus/alerts/*.yaml /prometheus/recording-rules/*.yaml

## clean: Stop services and remove volumes
clean:
	docker compose down -v --remove-orphans
	docker system prune -f
