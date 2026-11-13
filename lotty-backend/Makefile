
.PHONY: help lint format format-check test coverage check format-fix

# Show available commands
help:
	@echo "Available commands:"
	@echo "  make lint          - Run Ruff linter"
	@echo "  make format        - Format Python code"
	@echo "  make format-check  - Check code formatting"
	@echo "  make test          - Run tests"
	@echo "  make coverage      - Run tests with coverage"
	@echo "  make check         - Run all quality checks"
	@echo "  make format-fix    - Fix Ruff lint issues and format Python code"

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
