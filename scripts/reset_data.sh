#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

# Ensure we are in the correct project.
if [[ ! -f compose.yaml || ! -d backend/app ]]; then
    echo "Error: Incorrect project directory."
    exit 1
fi

# Resolve the configured Docker data directory.
DATA_DIR=$(docker compose config --environment |
    awk '/^PAINTER_DATA_DIR=/ {
        sub(/^PAINTER_DATA_DIR=/, "")
        print
    }')

DATA_DIR="${DATA_DIR:-./data}"
DATA_DIR=$(realpath -m -- "$DATA_DIR")

echo "Data directory: $DATA_DIR"
echo "All previous painting runs and database records will be deleted."

read -r -p "Type RESET to continue: " confirmation

if [[ "$confirmation" != "RESET" ]]; then
    echo "Reset cancelled."
    exit 1
fi

# Stop the application.
docker compose down

mkdir -p "$DATA_DIR"

# Acquire the existing application lock.
# Never delete the lock file itself.
exec 9>>"$DATA_DIR/painter.run.lock"

if ! flock -n 9; then
    echo "Error: Another process is using the painting store."
    exit 1
fi

# Delete generated painting artifacts.
rm -rf -- \
    "$DATA_DIR/runs" \
    "$DATA_DIR/painter-demos" \
    "$DATA_DIR/critic-demos"

# Delete the SQLite database and associated files.
rm -f -- \
    "$DATA_DIR/painter.sqlite3" \
    "$DATA_DIR/painter.sqlite3-wal" \
    "$DATA_DIR/painter.sqlite3-shm" \
    "$DATA_DIR/painter.sqlite3-journal"

# Recreate the output directories.
mkdir -p \
    "$DATA_DIR/runs" \
    "$DATA_DIR/painter-demos" \
    "$DATA_DIR/critic-demos"

echo "Reset completed successfully."
echo "Start the application using: sh scripts/start.sh"
