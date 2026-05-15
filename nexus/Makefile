.PHONY: up down build logs shell-backend shell-worker test-backend

up:
	docker compose up -d

down:
	docker compose down

build:
	docker compose build

logs:
	docker compose logs -f

shell-backend:
	docker compose exec backend /bin/bash

shell-worker:
	docker compose exec worker /bin/bash

migrate:
	docker compose exec backend alembic upgrade head

test-backend:
	docker compose exec backend pytest
