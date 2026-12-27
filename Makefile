# On Windows, run these in Git Bash or WSL. Needs Docker, Node 22 and make.
API = docker compose exec -T api
WEB = cd frontend && npm run -s

.PHONY: demo demo-stop demo-clear up down migrate revision seed admin test test-api test-web e2e lint lint-api lint-web api-client translations emails

up:
	docker compose up -d --build --wait

down:
	docker compose down

migrate:
	$(API) alembic upgrade head

revision:
	@test -n "$(m)" || { echo 'Usage: make revision m="message"'; exit 1; }
	$(API) alembic revision --autogenerate -m "$(m)"

seed:
	$(API) python -m app.seed

admin:
	docker compose exec api python -m app.create_admin

# Add -j2 to run the backend and frontend halves side by side.
test: test-api test-web
test-api:
	$(API) pytest -q -p no:cacheprovider
test-web:
	$(WEB) test

# Browser tests against the running stack with demo data.
e2e: export SEED_DEMO_PASSWORD ?= $(shell grep -E '^SEED_DEMO_PASSWORD=' .env | cut -d= -f2-)
e2e:
	$(WEB) test:e2e

# Ivan's business on any phone, through a temporary public address. See docs/demo.md.
demo:
	bash scripts/demo.sh start
demo-stop:
	bash scripts/demo.sh stop
demo-clear:
	bash scripts/demo.sh clear

lint: lint-api lint-web
lint-api:
	$(API) sh -c "ruff check --no-cache . && ruff format --no-cache --check . && mypy --cache-dir=/tmp/mypy"
lint-web:
	$(WEB) lint
	$(WEB) typecheck

api-client:
	$(API) python -m app.export_openapi > frontend/openapi.json
	$(WEB) api-client

# Sheets for the people who check the isiXhosa and Afrikaans texts. See docs/translations.md.
translations:
	$(WEB) translations

# Without SMTP_HOST, emails are written to files. This shows the latest five.
emails:
	docker compose exec -T worker sh -c 'ls -t /outbox/*.eml | head -5 | xargs -r cat'
