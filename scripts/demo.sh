#!/usr/bin/env bash
# Shows Ivan's business on any phone through a temporary public address. See docs/demo.md.
#   scripts/demo.sh start | stop | clear
set -euo pipefail
cd "$(dirname "$0")/.."

setting() { grep -E "^$1=" .env | tail -1 | cut -d= -f2- | tr -d '"\r' || true; }
tunnel() { docker compose --profile demo "$@"; }

start() {
  [ -f .env ] || cp .env.example .env
  if [ -z "$(setting DEMO_WHATSAPP)" ]; then
    echo "Put the WhatsApp number for the demo in .env first, for example DEMO_WHATSAPP=0821234567"
    exit 1
  fi
  # The demo can be reached from the internet, so the example password is not good enough.
  case "$(setting SEED_DEMO_PASSWORD)" in
    "" | demo-password-1)
      sed -i '/^SEED_DEMO_PASSWORD=/d' .env
      printf '\nSEED_DEMO_PASSWORD=%s\n' "$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n')" >>.env
      echo "Made a new password for the demo accounts. It is in .env."
      ;;
  esac

  echo "Starting Khangela. The first time takes a few minutes."
  docker compose up -d --build --wait
  tunnel up -d --force-recreate tunnel
  local url=""
  for _ in $(seq 30); do
    url=$(tunnel logs --no-color --no-log-prefix tunnel 2>/dev/null |
      grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' | grep -v '//api\.' | tail -1 || true)
    [ -n "$url" ] && break
    sleep 2
  done
  if [ -z "$url" ]; then
    echo "No public address yet. Check the internet connection, then look at:"
    echo "  docker compose --profile demo logs tunnel"
    exit 1
  fi

  # The same site again, now knowing its public address. Nothing is built a second time.
  export SITE_URL="$url" ALLOWED_ORIGINS="[\"http://localhost:3100\",\"$url\"]"
  docker compose up -d --wait
  docker compose exec -T api alembic upgrade head
  docker compose exec -T api python -m app.seed
  docker compose exec -T api python -m app.demo

  cat <<TEXT

Khangela is on the internet for this demo:

  Ivan's page    $url/b/ivans-refrigeration-and-air-conditioning-services
  Dashboard      $url/login
                 ivan@demo.example, password $(setting SEED_DEMO_PASSWORD)

The address can take a minute to work. It changes every time, so share new links each time.
Keep this computer on and online. When you are done: make demo-stop
TEXT
}

stop() {
  tunnel stop tunnel
  docker compose up -d --wait
  echo "The public address is gone. Khangela still runs at http://localhost:3100"
}

clear_results() {
  docker compose exec -T api python -m app.demo --clear
}

case "${1:-}" in
  start) start ;;
  stop) stop ;;
  clear) clear_results ;;
  *) echo "Usage: scripts/demo.sh start | stop | clear" && exit 1 ;;
esac
