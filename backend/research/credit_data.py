"""Prepare the local CREDIT-01 input from the Board and NBER."""

import csv
import json
import math
import urllib.request

from . import curve_data as chronology
from . import curve_study as tools

CACHE = chronology.ROOT / "backend/.cache/credit"
INPUT = CACHE / "CREDIT-01-input.json"
PLAN = tools.REGISTRY / "CREDIT-01-v1.plan.json"
RESULT = tools.REGISTRY / "CREDIT-01-v1.result.json"
URLS = {
    "ebp.csv": "https://www.federalreserve.gov/econresdata/notes/feds-notes/2016/files/ebp_csv.csv",
    "nber.html": chronology.URLS["cycles.html"],
    "announce.html": chronology.URLS["bcdc.html"],
}


def premium(path):
    values = {}
    expected = tools.months("1973-01", "2026-11")
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["date"] > "2026-11-01":
                continue
            m = row["date"][:7]
            if m in values or row["date"] != m + "-01":
                raise ValueError("Invalid EBP date")
            values[m] = float(row["ebp"])
    if list(values) != expected or not all(map(math.isfinite, values.values())):
        raise ValueError("Invalid or incomplete monthly premium")
    return values


def main():
    CACHE.mkdir(exist_ok=True, parents=True)
    for name, url in URLS.items():
        path = CACHE / name
        if not path.exists():
            with urllib.request.urlopen(url, timeout=30) as response:
                path.write_bytes(response.read())
    turns = chronology.chronology(chronology.text(CACHE / "nber.html"), chronology.text(CACHE / "announce.html"))
    raw = json.dumps(
        {"ebp": premium(CACHE / "ebp.csv"), "turns": turns}, indent=2, sort_keys=True, allow_nan=False
    ).encode()
    if PLAN.exists() and tools.sha(raw) != json.loads(PLAN.read_bytes())["input_sha256"]:
        raise ValueError("Source revision detected. Restore the registered snapshot.")
    if INPUT.exists() and INPUT.read_bytes() != raw:
        raise ValueError("Preserve previous inputs")
    if not INPUT.exists():
        INPUT.write_bytes(raw)
    print(tools.sha(raw))


if __name__ == "__main__":
    main()
