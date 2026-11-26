#!/usr/bin/env bash
# Deploy the current working tree to the server and (re)build the stack.
# Run from your laptop at the repo root:
#   DEPLOY_HOST=ubuntu@<static-ip> deploy/deploy.sh
# Optional: DEPLOY_KEY=~/.ssh/lightsail.pem
# The server's ~/app/.env is never overwritten by this script.
set -euo pipefail

: "${DEPLOY_HOST:?set DEPLOY_HOST, e.g. ubuntu@1.2.3.4}"
SSH_OPTS=()
[[ -n "${DEPLOY_KEY:-}" ]] && SSH_OPTS=(-i "$DEPLOY_KEY")

cd "$(git rev-parse --show-toplevel)"

rsync -az --delete \
  -e "ssh ${SSH_OPTS[*]}" \
  --exclude .git --exclude '.env' --exclude '.env.*' \
  --exclude node_modules --exclude .next --exclude .venv \
  --exclude __pycache__ --exclude .pytest_cache --exclude .ruff_cache \
  ./ "$DEPLOY_HOST:app/"

ssh "${SSH_OPTS[@]}" "$DEPLOY_HOST" '
  set -e
  cd ~/app
  test -f .env || { echo "Missing ~/app/.env on the server (copy deploy/.env.prod.example)"; exit 1; }
  docker compose -f deploy/compose.prod.yml --env-file .env up -d --build --remove-orphans
  docker image prune -f >/dev/null
  docker compose -f deploy/compose.prod.yml --env-file .env ps
'
