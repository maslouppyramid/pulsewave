#!/bin/bash
set -eu
cd "$(dirname "$0")"
base="$HOME/Library/Application Support/PulseWave"
PY="$base/venv/bin/python"
if [[ ! -x "$PY" ]] || ! "$PY" -c 'import sys; assert sys.version_info >= (3,12)'; then
    echo "Run Start PulseWave.command with Python 3.12 or 3.13 first."
    exit 1
fi
if [[ ! -x "$base/replay/bin/python" ]]; then
    "$PY" -m venv "$base/replay"
fi
PY="$base/replay/bin/python"
"$PY" -m pip install --only-binary=:all: -r requirements-replay.txt
app="$PWD"
mkdir -p "$base/Runs"
cd "$base/Runs"
exec "$PY" "$app/reproduce.py" "$app"
