.PHONY: up down logs migrate install test test-backend test-frontend lint typecheck check
up:
	docker compose up --build -d --wait
down:
	docker compose down
logs:
	docker compose logs -f
migrate:
	docker compose exec backend alembic upgrade head
install:
	npm --prefix frontend ci
	uv sync --project backend --frozen
test: test-backend test-frontend
test-backend:
	cd backend && uv run --frozen pytest
test-frontend:
	npm --prefix frontend test
lint:
	cd backend && uv run --frozen ruff check .
	cd backend && uv run --frozen ruff format --check .
	npm --prefix frontend run lint
	npm --prefix frontend run format:check
typecheck:
	cd backend && uv run --frozen mypy
	npm --prefix frontend run typecheck
check: lint typecheck test
	npm --prefix frontend run build
