#!/bin/sh
# Start the local deployment and announce only after both health checks pass.
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
# Let Compose resolve .env and exported values; never source shell code or print secrets.
resolved=$(docker compose config --environment)
setting() {
    printf '%s\n' "$resolved" | awk -v key="$1" 'index($0,key "=")==1 {print substr($0,length(key)+2); exit}'
}
uid=$(setting PAINTER_UID)
gid=$(setting PAINTER_GID)
data=$(setting PAINTER_DATA_DIR)
unset resolved
export PAINTER_UID="${uid:-$(id -u)}"
export PAINTER_GID="${gid:-$(id -g)}"
mkdir -p -- "${data:-data}"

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
