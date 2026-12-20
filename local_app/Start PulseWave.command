#!/bin/bash
set -eu
cd "$(dirname "$0")"
PY="$HOME/Library/Application Support/PulseWave/venv/bin/python"
if [[ ! -x "$PY" ]]; then
    python_bin=""
    for p in /Library/Frameworks/Python.framework/Versions/3.{13,12,14}/bin/python3 /opt/homebrew/bin/python3 python3; do
        if "$p" -c 'import sys; assert (3,12)<=sys.version_info[:2]<=(3,14)' 2>/dev/null; then
            python_bin="$p"
            break
        fi
    done
    if [[ -z "$python_bin" ]]; then
        echo "Install Python 3.12 or 3.13 from python.org and then reopen this file."
        exit 1
    fi
    "$python_bin" -m venv "$(dirname "$(dirname "$PY")")"
fi
"$PY" -c 'import duckdb; assert duckdb.__version__=="2.0.1"' 2>/dev/null || "$PY" -m pip install --only-binary=:all: duckdb==2.0.1
exec "$PY" server.py
