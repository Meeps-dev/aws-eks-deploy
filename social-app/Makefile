.DEFAULT_GOAL := help
AUTH := services/auth
NOTIF := services/notification

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

install: ## Install both services with Poetry
	cd $(AUTH) && poetry install
	cd $(NOTIF) && poetry install

db: ## Create the local Postgres role and database
	createuser -s social 2>/dev/null || true
	psql -d postgres -c "ALTER ROLE social WITH PASSWORD 'social';"
	createdb -O social social_auth 2>/dev/null || true

auth: ## Run the auth service on :8001
	cd $(AUTH) && poetry run uvicorn app.main:app --reload --port 8001

notify: ## Run the notification service on :8002
	cd $(NOTIF) && poetry run uvicorn app.main:app --reload --port 8002

web: ## Serve the frontend on :5500
	cd frontend && python3 -m http.server 5500

test: ## Run every test suite
	cd $(AUTH) && poetry run pytest
	cd $(NOTIF) && poetry run pytest

cov: ## Run tests with coverage
	cd $(AUTH) && poetry run pytest --cov=app --cov-report=term-missing
	cd $(NOTIF) && poetry run pytest --cov=app --cov-report=term-missing

lint: ## Lint and format-check both services
	cd $(AUTH) && poetry run ruff check app tests
	cd $(NOTIF) && poetry run ruff check app tests

.PHONY: help install db auth notify web test cov lint
