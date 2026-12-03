
.PHONY: help lint format format-check test coverage check format-fix

# Show available commands
help:
	@$(info Available commands:)
	@$(info   make lint          - Run Ruff linter)
	@$(info   make format        - Format Python code)
	@$(info   make format-check  - Check code formatting)
	@$(info   make test          - Run tests)
	@$(info   make coverage      - Run tests with coverage)
	@$(info   make check         - Run all quality checks)
	@$(info   make format-fix    - Fix Ruff lint issues and format Python code)
	@$(info   make uvicorn-start - Start uvicorn local app)

# Code quality
lint:
	uv run ruff check .

format:
	uv run ruff format .

format-check:
	uv run ruff format --check .

# Testing
test:
	uv run python -m pytest

coverage:
	uv run pytest --cov=src --cov-report=term-missing

# Run all checks
check: lint format-check test

# Fix lint issues and format code
format-fix:
	uv run ruff check --fix .
	uv run ruff format .

uvicorn-start:
	uv run --env-file .env uvicorn lotty.bootstrap.api:app --reload --port 8080
