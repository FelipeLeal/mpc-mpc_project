# Set 'help' as the default command when running 'make'
.DEFAULT_GOAL := help

# Use docker-compose, but can be easily switched to 'docker compose' (the new CLI plugin)
COMPOSE = docker compose

# Define the primary service name for commands like 'shell'.
# Change 'app' to whatever your main service is called in docker-compose.yml
APP_SERVICE_NAME ?= mcp_server
MCP_HOST ?= localhost
MCP_PORT ?= 3001

.PHONY: help build down shell prune query

help: ## ✨ Show this help menu
	@echo "Usage: make [target]"
	@echo ""
	@echo "Available targets:"
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

# --- Docker Lifecycle ---
build: ## 🔨 Build the service image from scratch, without using cache
	@echo "Building service image..."
	@$(COMPOSE) build --no-cache

down: ## 🛑 Stop and remove all containers, networks, and volumes
	@echo "Tearing down services..."
	@$(COMPOSE) down --volumes --remove-orphans

rebuild: down build ## 🔨 Build services from scratch, without using cache
	@echo "Re-Building services..."

# --- Utilities ---
query: ## ❓ Send a query from a file (e.g., make query file=query.json)
	@if [ -z "$(file)" ]; then echo "Usage: make query file=<filename>"; exit 1; fi
	@echo "Sending query from $(file)..."
	@$(COMPOSE) run --rm --remove-orphans -iT $(APP_SERVICE_NAME) sh -c 'FILE=/data/project/$(file); \
	if [ ! -f "$$FILE" ]; then echo "File not found: $$FILE"; exit 1; fi; \
	if [ ! -r "$$FILE" ]; then echo "File not readable: $$FILE"; exit 1; fi; \
	if ! command -v curl >/dev/null 2>&1; then \
	  if [ -f /etc/alpine-release ]; then apk add --no-cache curl; else apt-get update && apt-get install -y curl; fi; \
	fi; \
	CURL_URL="http://$(MCP_HOST):$(MCP_PORT)/ask_gemini"; \
	echo "Posting to $$CURL_URL"; \
	curl -sS -X POST "$$CURL_URL" -H "Content-Type: application/json" --data-binary @"$$FILE"'


shell: ## 💻 Access a shell inside a new container
	@echo "Accessing shell for the '$(APP_SERVICE_NAME)' service..."
	@$(COMPOSE) run --rm -it $(APP_SERVICE_NAME) sh

prune: ## 🧹 Clean up unused Docker resources (containers, networks, images)
	@echo "Cleaning up Docker system..."
	@docker system prune -f
