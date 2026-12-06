#!/bin/sh
# Start the local deployment and announce only after both health checks pass.
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
export PAINTER_UID="${PAINTER_UID:-$(id -u)}"
export PAINTER_GID="${PAINTER_GID:-$(id -g)}"
mkdir -p "${PAINTER_DATA_DIR:-data}"

docker compose up --build -d --wait --wait-timeout 120

printf '\n%s\n' \
    'Agentic Painter is ready! Both containers are healthy.' \
    'Open in your browser: http://127.0.0.1:5173' \
    'Frontend: port 5173 (localhost only)' \
    'Backend API: http://127.0.0.1:5173/api (via frontend proxy)' \
    'API health: http://127.0.0.1:5173/api/health' \
    'Backend internal address: http://backend:8000 (not published to host)' \
    'View logs: docker compose logs -f' \
    'Stop: docker compose down'
