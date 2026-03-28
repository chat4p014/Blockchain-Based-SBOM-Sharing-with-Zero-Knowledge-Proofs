#!/usr/bin/env bash
# ============================================================================
#  setup-blockscout.sh
#  Install and connect Blockscout explorer to local Ganache (port 8545).
#
#  Usage:
#    ./setup-blockscout.sh          # start everything
#    ./setup-blockscout.sh stop     # tear down containers
#    ./setup-blockscout.sh reset    # destroy volumes and restart fresh
#    ./setup-blockscout.sh logs     # tail Blockscout logs
#    ./setup-blockscout.sh status   # show running containers
# ============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_FILE="$SCRIPT_DIR/docker-compose.yml"
PROJECT_NAME="blockscout-sbom"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

info()  { echo -e "${CYAN}[INFO]${NC}  $*"; }
ok()    { echo -e "${GREEN}[OK]${NC}    $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC}  $*"; }
err()   { echo -e "${RED}[ERROR]${NC} $*"; exit 1; }

# ── Pre-flight checks ──────────────────────────────────────────────────────

check_docker() {
    if ! command -v docker &>/dev/null; then
        err "Docker is not installed. Install from https://docs.docker.com/get-docker/"
    fi
    if ! docker info &>/dev/null; then
        err "Docker daemon is not running. Please start Docker Desktop."
    fi
    ok "Docker is available"
}

check_docker_compose() {
    if docker compose version &>/dev/null; then
        COMPOSE_CMD="docker compose"
    elif command -v docker-compose &>/dev/null; then
        COMPOSE_CMD="docker-compose"
    else
        err "Docker Compose is not installed. Install from https://docs.docker.com/compose/install/"
    fi
    ok "Docker Compose is available ($COMPOSE_CMD)"
}

check_ganache() {
    info "Checking Ganache on port 8545..."
    if curl -s -o /dev/null -w "%{http_code}" \
        -X POST http://127.0.0.1:8545 \
        -H "Content-Type: application/json" \
        --data '{"jsonrpc":"2.0","method":"eth_blockNumber","params":[],"id":1}' \
        --max-time 3 | grep -q "200"; then
        ok "Ganache is running on port 8545"
    else
        warn "Ganache does not appear to be running on port 8545"
        echo ""
        echo "  Start it with one of:"
        echo "    ganache --port 8545 --deterministic"
        echo "    (or open Ganache GUI and click Quickstart)"
        echo ""
        read -rp "Continue anyway? Blockscout will retry until Ganache is up. [y/N] " ans
        if [[ ! "$ans" =~ ^[Yy] ]]; then
            exit 0
        fi
    fi
}

# ── Commands ────────────────────────────────────────────────────────────────

cmd_start() {
    info "Starting Blockscout + PostgreSQL..."
    $COMPOSE_CMD -f "$COMPOSE_FILE" -p "$PROJECT_NAME" up -d --pull always

    echo ""
    ok "Blockscout is starting up."
    echo ""
    echo "  Explorer UI:  http://localhost:3000"
    echo "  Backend API:  http://localhost:4000/api/v2"
    echo ""
    info "First launch takes 1-2 minutes for DB migration and initial sync."
    info "Run '$0 logs' to watch progress."
}

cmd_stop() {
    info "Stopping Blockscout..."
    $COMPOSE_CMD -f "$COMPOSE_FILE" -p "$PROJECT_NAME" down
    ok "Stopped."
}

cmd_reset() {
    warn "This will destroy all indexed data and restart from scratch."
    read -rp "Are you sure? [y/N] " ans
    if [[ ! "$ans" =~ ^[Yy] ]]; then
        exit 0
    fi
    info "Removing containers and volumes..."
    $COMPOSE_CMD -f "$COMPOSE_FILE" -p "$PROJECT_NAME" down -v
    ok "Cleaned up. Starting fresh..."
    cmd_start
}

cmd_logs() {
    $COMPOSE_CMD -f "$COMPOSE_FILE" -p "$PROJECT_NAME" logs -f --tail=100 backend
}

cmd_status() {
    $COMPOSE_CMD -f "$COMPOSE_FILE" -p "$PROJECT_NAME" ps
}

# ── Main ────────────────────────────────────────────────────────────────────

main() {
    local action="${1:-start}"

    case "$action" in
        start)
            check_docker
            check_docker_compose
            check_ganache
            cmd_start
            ;;
        stop)
            check_docker
            check_docker_compose
            cmd_stop
            ;;
        reset)
            check_docker
            check_docker_compose
            cmd_reset
            ;;
        logs)
            check_docker
            check_docker_compose
            cmd_logs
            ;;
        status)
            check_docker
            check_docker_compose
            cmd_status
            ;;
        *)
            echo "Usage: $0 {start|stop|reset|logs|status}"
            exit 1
            ;;
    esac
}

main "$@"
