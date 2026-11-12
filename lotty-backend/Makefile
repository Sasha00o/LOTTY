
.PHONY: help lint format format-check test coverage check

# Show available commands
help:
	@echo "Available commands:"
	@echo "  make lint          - Run Ruff linter"
	@echo "  make format        - Format Python code"
	@echo "  make format-check  - Check code formatting"
	@echo "  make test          - Run tests"
	@echo "  make coverage      - Run tests with coverage"
	@echo "  make check         - Run all quality checks"

# Code quality
lint:
	uv run ruff check .

format:
	uv run ruff format .

format-check:
	uv run ruff format --check .

# Testing
test:
	uv run pytest

coverage:
	uv run pytest --cov=src --cov-report=term-missing

# Run all checks
check: lint format-check test
