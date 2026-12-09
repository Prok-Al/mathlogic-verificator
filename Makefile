.PHONY: install lint format typecheck test check api build up watch

install:
	uv sync --all-packages

lint:
	uv run ruff check

format:
	uv run ruff format
	uv run ruff check --fix

typecheck:
	uv run mypy src

test:
	uv run pytest

check: lint typecheck test

api:
	uv run python -m api.main

build:
	docker buildx bake

up:
	docker compose up

watch:
	docker compose watch
