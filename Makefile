.PHONY: setup dev fmt fmt-check lint typecheck import-linter test test-golden openapi types db-migrate check clean

# uv lives in ~/.local/bin (installed by its official installer); make it visible.
export PATH := $(HOME)/.local/bin:$(PATH)

# One command to set up a fresh clone. Must work before anything else.
setup:
	cd backend && uv sync --all-extras
	npm ci --no-audit --no-fund
	@if command -v pre-commit >/dev/null 2>&1; then pre-commit install; else echo "pre-commit is not installed; run 'pip install pre-commit && pre-commit install' to enable git hooks."; fi

# Run the whole system locally (needs Docker).
dev:
	@if ! command -v docker >/dev/null 2>&1; then echo "Docker is not installed. Install Docker, then run 'make dev' again."; exit 1; fi
	docker compose up --build

fmt:
	cd backend && uv run ruff format app tests
	npm run fmt --workspace=frontend --workspace=mobile --workspace=@siftly/i18n

fmt-check:
	cd backend && uv run ruff format --check app tests
	npm run fmt:check --workspace=frontend --workspace=mobile --workspace=@siftly/i18n

lint:
	cd backend && uv run ruff check app tests
	npm run lint --workspace=frontend --workspace=mobile

typecheck:
	cd backend && uv run mypy app tests/architecture tests/unit tests/security
	npm run typecheck --workspace=frontend --workspace=mobile

import-linter:
	cd backend && uv run lint-imports

test:
	cd backend && (uv run pytest -q; rc=$$?; if [ $$rc -eq 5 ]; then echo "no backend tests yet (added in Phase 7)"; exit 0; fi; exit $$rc)
	npm test --workspace=frontend --workspace=mobile

test-golden:
	cd backend && (uv run pytest -q -m golden; rc=$$?; if [ $$rc -eq 5 ]; then echo "no golden tests yet (added in Phase 7)"; exit 0; fi; exit $$rc)

# Write the OpenAPI file from the FastAPI app.
openapi:
	@if [ ! -f backend/scripts/write_openapi.py ]; then echo "openapi: backend/scripts/write_openapi.py does not exist yet."; exit 1; fi
	cd backend && uv run python scripts/write_openapi.py

# Generate shared API types from the OpenAPI file for web and mobile.
types: openapi
	npx openapi-typescript backend/openapi.json -o packages/api-types/src/generated.ts

# Apply database migrations (Alembic is initialised in Phase 6).
db-migrate:
	@if [ ! -f backend/alembic.ini ]; then echo "db-migrate: Alembic is not initialised yet (Phase 6)."; exit 1; fi
	cd backend && uv run alembic upgrade head

# Everything, in one command. Must pass on a fresh clone.
check: fmt-check lint typecheck import-linter test

clean:
	rm -rf backend/.venv backend/.pytest_cache backend/.mypy_cache backend/.ruff_cache backend/htmlcov
	rm -rf node_modules frontend/node_modules frontend/dist mobile/node_modules
	find . -name "__pycache__" -type d -prune -exec rm -rf {} +
	find . -name "*.pyc" -delete
