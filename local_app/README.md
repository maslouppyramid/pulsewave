# PulseWave 2.0 · Local research preview

Keep this folder private. Extract the whole Mac ZIP into a writable folder, such as Documents. The historical data belongs outside the public Git repository.

## Start on Apple Silicon

1. Python 3.9.6 or later is required. macOS-provided Python 3.9.6 should work, so you can skip the large Python download. The first launch installs DuckDB 1.4.4 into an isolated environment.
2. In Finder, open Applications → Utilities → Terminal. Type `/bin/bash ` including the trailing space, then drag `Start PulseWave.command` from the extracted folder into Terminal and press Return. Running it through bash bypasses Finder's executable-permission check. Keep the Terminal window open. PulseWave opens in your browser. Press Control+C to stop it.
3. The first launch needs internet access to download DuckDB. Later launches work offline.

If startup reports missing Python, you can inspect available versions using `/usr/bin/python3 --version` and `which -a python3`. The app does not need Python 3.13 specifically.

The default chart uses a 74-symbol December 2026 archive. Select Research for 32 discovery and 90 development histories. The two archives have different coverage. Each chart shows its own first and last date. 1Y shows up to 252 sessions. The gold line is a 50-session simple moving average. TradingView Lightweight Charts 5.4.0 is bundled under Apache 2.0 (see LICENSE). There is no broker connection, trading or live refresh.

The read-only server listens on IPv4 loopback. Other processes on your computer can access it. The 89 locked histories are included in the underlying Parquet snapshot for reproduction but excluded from the viewer and its chart endpoints. Keep a separate backup of the originals.

## Optional Round 1 audit

After initial setup, open Reproduce Round 1.command. Allow internet access for the first dependency installation. Keep the Mac awake and allow several GB of free space. This CPU-intensive rebuild can take tens of minutes or longer. It uses two workers and a fresh private folder under ~/Library/Application Support/PulseWave/Runs each time. The raw ZIP and metadata ZIP are checked against fixed hashes. The original engine is bundled at revision ec8160e. External pickle imports are disabled. No research registry writes occur.

The command compares the resulting JSON with the archived Round 1 benchmark, including the already published Set B results. This is a historical audit, not a fresh holdout validation of v1.2. The terminal prints the results folder. Read comparison.json for differences in the order [field path, archived value, regenerated value]. A mismatch returns a nonzero exit status. These run folders include full copies of data and locally generated Python caches. Keep them private.

## Source build

From a full repository checkout with Node installed, run npm --prefix frontend ci and then python3 local_app/package_local.py /path/to/extracted-backup /path/to/new-folder. Use an output folder outside the repo. Run check_local.py from the assembled folder with Python 3.12 and DuckDB 2.0.1 to test the local API and watchlist.
