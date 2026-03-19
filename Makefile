.PHONY: install playwright up down logs lint format up-b up-db down-v run-full run-fed run-kad test-mas

install:
	poetry install

playwright:
	poetry run playwright install --with-deps chromium

up:
	docker compose up

up-b:
	docker compose up --build

up-db:
	docker compose up -d db

down:
	docker compose down

down-v:
	docker compose down -v

logs:
	docker compose logs -f parser

# Три режима запуска (сначала поднимите БД: make up-db)
run-full:
	docker compose run --rm parser

run-fed:
	docker compose run --rm -e FEDRESURS_ONLY=true parser

run-kad:
	docker compose run --rm -e KAD_ONLY=true parser

lint:
	poetry run ruff check src

format:
	poetry run black src
	poetry run isort src

test-mas:
	poetry run pytest tests/test_massive.py -q