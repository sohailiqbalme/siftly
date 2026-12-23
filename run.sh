#!/usr/bin/env bash
# Rebuild and run the Siftly Docker Compose stack with the latest local updates.
#
# By default, this script stops existing containers, rebuilds images completely
# (--no-cache --pull), recreates and starts all services (db, backend, frontend,
# frontend-prod), waits for health checks, and verifies the HTTP endpoints.
# The PostgreSQL volume (fyp-db-data) is preserved unless --reset-db is passed.
#
# Usage: ./run.sh [options]
# Run `./run.sh --help` to see all options.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$REPO_ROOT"

MODE="all"          # all | dev | prod-frontend
FULL_REBUILD=1      # 1 = --no-cache --pull, 0 = incremental --build
RESET_DB=0          # 1 = pass -v to docker compose down
ASSUME_YES=0
FOLLOW_LOGS=0
DOWN_ONLY=0

usage() {
  cat <<'EOF'
Usage: ./run.sh [options]

Options:
  --all            Build and run db, backend, frontend, and frontend-prod (default)
  --dev            Build and run db, backend, and frontend (Vite dev server only)
  --prod-frontend  Build and run db, backend, and frontend-prod (nginx only)
  --quick          Skip --no-cache --pull (use Docker build cache)
  --reset-db       Also delete the Postgres volume (docker compose down -v)
  -y, --yes        Skip confirmation prompt for --reset-db
  --logs           Follow container logs after startup
  --down           Stop and remove containers (keeps database volume) and exit
  -h, --help       Show this help message

Examples:
  ./run.sh                 # Complete clean rebuild and start all services
  ./run.sh --dev           # Complete clean rebuild for dev (db + backend + frontend)
  ./run.sh --quick         # Rebuild with cache and restart
  ./run.sh --reset-db      # Wipe DB volume, rebuild completely, and start fresh
  ./run.sh --down          # Stop all containers
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --all)           MODE="all" ;;
    --dev)           MODE="dev" ;;
    --prod-frontend) MODE="prod-frontend" ;;
    --quick)         FULL_REBUILD=0 ;;
    --reset-db)      RESET_DB=1 ;;
    -y|--yes)        ASSUME_YES=1 ;;
    --logs)          FOLLOW_LOGS=1 ;;
    --down)          DOWN_ONLY=1 ;;
    -h|--help)       usage; exit 0 ;;
    *)
      echo "Unknown option: $1" >&2
      echo "Run './run.sh --help' for usage." >&2
      exit 1
      ;;
  esac
  shift
done

# Preflight checks
if ! command -v docker >/dev/null 2>&1; then
  echo "Error: Docker is not installed. Install Docker Desktop and try again." >&2
  exit 1
fi

if ! docker compose version >/dev/null 2>&1; then
  echo "Error: 'docker compose' plugin is not available." >&2
  exit 1
fi

if ! docker info >/dev/null 2>&1; then
  echo "Error: Docker daemon is not running. Start Docker Desktop and try again." >&2
  exit 1
fi

if [[ "$DOWN_ONLY" -eq 1 ]]; then
  echo "Stopping Siftly containers (preserving database volume)..."
  docker compose down --remove-orphans
  echo "Stopped."
  exit 0
fi

if [[ ! -f "$REPO_ROOT/.env" ]]; then
  echo "Error: .env file not found at $REPO_ROOT/.env" >&2
  echo "Copy .env.example to .env and fill in the required values (e.g. POSTGRES_PASSWORD)." >&2
  exit 1
fi

echo "Validating docker-compose.yml..."
docker compose config --quiet

case "$MODE" in
  all)           SERVICES=(db backend frontend frontend-prod) ;;
  dev)           SERVICES=(db backend frontend) ;;
  prod-frontend) SERVICES=(db backend frontend-prod) ;;
esac

if [[ "$RESET_DB" -eq 1 ]]; then
  if [[ "$ASSUME_YES" -ne 1 ]]; then
    echo "WARNING: --reset-db will DELETE the PostgreSQL volume (fyp-db-data) and all saved data."
    read -r -p "Continue? [y/N] " reply
    case "$reply" in
      [yY]|[yY][eE][sS]) ;;
      *) echo "Aborted."; exit 0 ;;
    esac
  fi
  echo "Stopping containers and removing volumes..."
  docker compose down -v --remove-orphans
else
  echo "Stopping existing containers (keeping database volume)..."
  docker compose down --remove-orphans
fi

if [[ "$FULL_REBUILD" -eq 1 ]]; then
  echo "Rebuilding images completely (no cache, pulling latest base images): ${SERVICES[*]}"
  docker compose build --no-cache --pull "${SERVICES[@]}"
else
  echo "Rebuilding images with cache: ${SERVICES[*]}"
  docker compose build "${SERVICES[@]}"
fi

echo "Starting containers and waiting for health checks..."
docker compose up -d --force-recreate --remove-orphans --wait "${SERVICES[@]}"

wait_for_url() {
  local label="$1"
  local url="$2"
  local attempts=20
  if ! command -v curl >/dev/null 2>&1; then
    echo "  [skip] curl not installed; could not probe ${label} (${url})"
    return 0
  fi
  local i
  for ((i = 1; i <= attempts; i++)); do
    if curl --fail --silent --show-error --max-time 3 "$url" >/dev/null 2>&1; then
      echo "  [ok]   ${label}: ${url}"
      return 0
    fi
    sleep 1
  done
  echo "  [fail] ${label}: ${url} did not respond after ${attempts}s" >&2
  return 1
}

echo "Checking service endpoints..."
PROBE_FAILED=0
wait_for_url "Backend health" "http://127.0.0.1:8000/health" || PROBE_FAILED=1
if [[ "$MODE" == "all" || "$MODE" == "dev" ]]; then
  wait_for_url "Frontend (dev)" "http://127.0.0.1:5173/" || PROBE_FAILED=1
fi
if [[ "$MODE" == "all" || "$MODE" == "prod-frontend" ]]; then
  wait_for_url "Frontend (prod/nginx)" "http://127.0.0.1:8080/" || PROBE_FAILED=1
fi

echo ""
echo "Container status:"
docker compose ps

echo ""
if [[ "$PROBE_FAILED" -ne 0 ]]; then
  echo "Warning: One or more HTTP health probes failed. Check logs with: docker compose logs -f" >&2
  exit 1
fi

echo "Siftly is up and running."
echo "  Backend API:         http://localhost:8000"
echo "  Backend Health:      http://localhost:8000/health"
echo "  OpenAPI Docs:        http://localhost:8000/docs"
if [[ "$MODE" == "all" || "$MODE" == "dev" ]]; then
  echo "  Frontend (Vite dev): http://localhost:5173"
fi
if [[ "$MODE" == "all" || "$MODE" == "prod-frontend" ]]; then
  echo "  Frontend (nginx):    http://localhost:8080"
fi
echo ""
echo "Useful commands:"
echo "  docker compose logs -f    # Follow logs"
echo "  ./run.sh --down           # Stop containers"

if [[ "$FOLLOW_LOGS" -eq 1 ]]; then
  exec docker compose logs -f "${SERVICES[@]}"
fi
