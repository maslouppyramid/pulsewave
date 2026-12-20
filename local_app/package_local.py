"""Assemble the private app outside Git from an extracted PulseWave research backup."""

import shutil
import subprocess
import sys
from pathlib import Path

from reproduce import ARCHIVES, HERE, REVISION

source, dest = [Path(arg).resolve() for arg in sys.argv[1:]]
root = HERE.parent
if dest.is_relative_to(root):
    raise ValueError("Choose a private location outside the repository")
dest.mkdir(mode=0o700)
for path in HERE.iterdir():
    if path.is_file() and path.suffix in {".py", ".md", ".html", ".command", ".txt"}:
        shutil.copy2(path, dest)
for name in [*ARCHIVES, "PULSEWAVE_WATCHLIST_CACHE.zip", "PulseWave-211.parquet", "PulseWave-211.csv"]:
    shutil.copy2(source / name, dest)
charts = root / "frontend/node_modules/lightweight-charts"
shutil.copy2(charts / "LICENSE", dest)
shutil.copy2(charts / "dist/lightweight-charts.standalone.production.js", dest / "charts.js")
subprocess.run(
    ["git", "archive", "--format=tar.gz", f"--output={dest / 'round1.tar.gz'}", REVISION, "backend", "watchlist.json"],
    cwd=root,
    check=True,
)
subprocess.run(
    ["git", "show", REVISION + ":watchlist.json"], cwd=root, check=True, stdout=(dest / "watchlist.json").open("wb")
)
