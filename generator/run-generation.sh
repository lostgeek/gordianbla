#!/usr/bin/env bash
set -euo pipefail

# Cron can start this script without the directory that contains primitive.
export PATH="/usr/local/bin:${PATH:-/usr/bin:/bin}"

# Optional timezone support (container default if not set)
: "${TZ:=UTC}"

echo "🧩 [generator] Starting daily generation at $(date -u +"%Y-%m-%d %H:%M:%S") UTC (TZ=${TZ})"

if ! primitive_path=$(command -v primitive); then
    echo "[generator] Cannot find primitive on PATH=${PATH}" >&2
    exit 127
fi
echo "[generator] Using primitive at ${primitive_path}"

cd /app

# Generate puzzles for the next 7 days for all formats
echo "🔄 [generator] Generating eternal puzzles..."
/usr/local/bin/python -u /app/generator/main.py -type daily -format eternal -cron 7

echo "🔄 [generator] Generating standard puzzles..."
/usr/local/bin/python -u /app/generator/main.py -type daily -format standard -cron 7

echo "🔄 [generator] Generating neo puzzles..."
/usr/local/bin/python -u /app/generator/main.py -type daily -format neo -cron 7

echo "🔄 [generator] Generating startup puzzles..."
/usr/local/bin/python -u /app/generator/main.py -type daily -format startup -cron 7

echo "✅ [generator] Finished generation at $(date -u +"%Y-%m-%d %H:%M:%S") UTC"
