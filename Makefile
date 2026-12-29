APP  := http://localhost:8080
PROM := http://localhost:9090

.DEFAULT_GOAL := help
.PHONY: help up down reset ps logs alerts rules check break-errors break-latency recover open

help: ## Show this help
	@awk -F ':.*## ' '/^[a-z-]+:.*## / {printf "  %-15s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

up: ## Start the demo
	docker compose up -d

down: ## Stop the demo, keep the metrics
	docker compose down

reset: ## Stop the demo and DELETE its metrics
	docker compose down -v

ps: ## Show container status (sloth should be "Exited (0)")
	docker compose ps -a

logs: ## Follow the logs of all services
	docker compose logs -f

alerts: ## Follow the alert notifications
	docker compose logs -f demo-app

rules: ## Regenerate rules after editing slos/, then reload Prometheus
	docker compose run --rm sloth
	curl -fsS -X POST $(PROM)/-/reload

check: ## Validate the SLO specs and the Prometheus config
	docker compose run --rm sloth validate -i /slos
	docker compose run --rm --no-deps --entrypoint promtool prometheus check config /etc/prometheus/prometheus.yml

break-errors: ## Incident: 50% of requests fail
	curl -fsS -X POST '$(APP)/chaos?error_rate=0.5'

break-latency: ## Incident: 60% of requests are slow
	curl -fsS -X POST '$(APP)/chaos?slow_rate=0.6'

recover: ## End the incident
	curl -fsS -X POST '$(APP)/chaos?error_rate=0.001&slow_rate=0.002'

open: ## Open the Grafana dashboard (macOS)
	open http://localhost:3000
