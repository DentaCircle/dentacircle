.PHONY: lint typecheck test check db-up db-down api-dev migrate web-dev web-build api-types create-user seed-demo dev

API_HOST ?= 127.0.0.1

lint:
	cd apps/api && uv run ruff check . && uv run ruff format --check .
	cd apps/web && pnpm lint

typecheck:
	cd apps/api && uv run mypy
	cd apps/web && pnpm typecheck

test:
	cd apps/api && uv run pytest
	cd apps/web && pnpm test

check: lint typecheck test

db-up:
	docker compose up -d --wait db

dev: db-up
	$(MAKE) migrate
	$(MAKE) -j2 api-dev web-dev

db-down:
	docker compose down

api-dev:
	cd apps/api && uv run uvicorn dentacircle.main:app --reload --host "$(API_HOST)" --port 8000 --no-access-log

migrate:
	cd apps/api && uv run alembic upgrade head

web-dev:
	cd apps/web && pnpm dev

web-build:
	cd apps/web && pnpm build

create-user:
	cd apps/api && uv run python scripts/create_user.py $(ARGS)

seed-demo:
	cd apps/api && uv run python scripts/seed_demo.py

api-types:
	cd apps/api && uv run python scripts/export_openapi.py
	cd apps/web && pnpm exec openapi-typescript ../api/openapi.json -o lib/api/schema.d.ts
