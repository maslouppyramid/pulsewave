"""Build a private, chart-only supplement from the recovered Tiingo ZIP.
Pass the output outside the repository to PULSEWAVE_PRIVATE_HISTORY.
"""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

published = set(json.loads(Path("public/data/index.json").read_text())["watchlist"])
out = Path(sys.argv[2]).resolve()
if Path.cwd().resolve().parent in out.parents:
    raise ValueError("Keep private history outside the repository")
extra = {}
with ZipFile(sys.argv[1]) as source:
    for name in source.namelist():
        symbol = Path(name).stem
        if symbol in published or not name.endswith(".json"):
            continue
        rows = json.loads(source.read(name))
        if not rows:
            continue
        extra[symbol] = [
            [r["date"][:10], r["adjOpen"], r["adjHigh"], r["adjLow"], r["adjClose"], r["adjVolume"]]
            for r in rows[-1300:]
        ]
out.write_text(json.dumps(extra, separators=(",", ":"), allow_nan=False))
print(len(extra), "archived symbols", sorted(extra)[:15])
