.PHONY: hooks secrets dev web worker migrate check eval eval-consultant smoke-live

# Tests create and drop their own databases on this server.
export TEST_DATABASE_URL ?= postgresql+psycopg://anueron@127.0.0.1:5433/anueron

hooks: ## Turn on secret-scanning Git hooks
	git config core.hooksPath .githooks

secrets: ## Scan history and working files
	gitleaks git --redact --no-banner .
	gitleaks dir --redact --no-banner .

dev: migrate ## Run the database and API with reload
	cd backend && uv run --locked uvicorn --factory app.main:create_app --reload --no-access-log --no-proxy-headers

web: ## Run the screens with reload, on http://localhost:5173
	cd frontend && npm ci && npm run dev

worker: ## Run background jobs
	cd backend && uv run --locked python -m app.worker

migrate: ## Start the database and apply migrations
	docker compose up --detach --wait db
	cd backend && uv run --locked alembic upgrade head

eval: ## Measure the saved calls against their persona cards
	cd backend && uv run --locked python -m app.evaluation

eval-consultant: ## Ask the real model the 20 fixed questions once; costs a few rupees
	cd backend && uv run --locked pytest -q tests/api/assistant/measure_consultant.py

smoke-live: ## Send one made-up order through the real Sarvam; asks first, costs under 2 rupees
	cd backend && uv run --locked python -m tests.smoke_live

check: secrets ## Format, lint, types, tests, secret scan
	cd backend && uv run --locked ruff format --check .
	cd backend && uv run --locked ruff check .
	cd backend && uv run --locked mypy
	cd backend && uv run --locked pytest
	cd frontend && npm ci && npm run check
