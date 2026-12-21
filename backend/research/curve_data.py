"""Normalize CURVE-01 source snapshots into a versioned local input."""

import csv
import hashlib
import html
import json
import re
import urllib.request
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "backend/.cache/curve"
INPUT = CACHE / "CURVE-01-input.json"
URLS = {
    "spread.csv": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=T10Y3M",
    "spreadm.csv": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=T10Y3MM",
    "ny.csv": "https://www.newyorkfed.org/medialibrary/media/research/capital_markets/yield/assets/data/yield.csv",
    "cycles.html": "https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions",
    "bcdc.html": "https://www.nber.org/research/business-cycle-dating/business-cycle-dating-committee-announcements",
}


def month(s):
    return datetime.strptime(s, "%B %Y").strftime("%Y-%m")


def text(path):
    return " ".join(html.unescape(re.sub("<[^>]*>", " ", path.read_text())).split())


def chronology(cycles, notices):
    dates = re.findall(r"([A-Z][a-z]+ (?:19|20)\d{2}) \(\d{4}Q\d\)", cycles)
    turns = [month(s) for s in dates if "1969" <= s[-4:] <= "2020"]
    found = re.findall(
        r"([A-Z][a-z]+ \d+, \d{4}) (?:Announcement|Determination) of (?:the )?([A-Z][a-z]+ \d{4}) (?:business cycle )?(peak|trough)",
        notices,
        flags=re.IGNORECASE,
    )
    announcements = {
        (month(m), kind.lower()): datetime.strptime(d, "%B %d, %Y").date().isoformat() for d, m, kind in found
    }
    if len(turns) != 16 or sorted(set(turns)) != turns or turns[-1] != "2020-04":
        raise ValueError("Review NBER table")
    records = []
    for i, m in enumerate(turns):
        kind = ("peak", "trough")[i % 2]
        day = announcements.get((m, kind))
        if i >= 4 and (not day or day[:7] <= m):
            raise ValueError(f"Missing announcement for {m}")
        records.append({"turn": m, "kind": kind, "announced": day})
    if [r["announced"] for r in records[4:]] != sorted(r["announced"] for r in records[4:]):
        raise ValueError("Check release order")
    return records


def read(path):
    with path.open(newline="") as src:
        rows = csv.reader(src)
        next(rows)
        yield from rows


def normalize(folder):
    early = {}
    for row in read(folder / "ny.csv"):
        if len(early) == 240:
            break
        # The archive starts in 1962. Use only its published spread column.
        d, m, y = row[0].split("-")
        key = datetime.strptime(f"{d}-{m}-19{y}", "%d-%b-%Y").strftime("%Y-%m")
        if (
            key in early
            or not "1962-01" <= key <= "1981-12"
            or abs(Decimal(row[1]) - Decimal(row[3]) - Decimal(row[4])) > Decimal("0.011")
        ):
            raise ValueError("Review NY Fed archive")
        early[key] = float(row[4])
    daily = defaultdict(list)
    prev = ""
    for day, v in read(folder / "spread.csv"):
        if day > "2026-11-30":
            break
        if day <= prev:
            raise ValueError("Unordered or duplicate daily observations")
        prev = day
        if v:
            daily[day[:7]].append(Decimal(v))
    ref = {day[:7]: Decimal(v) for day, v in read(folder / "spreadm.csv") if day[:7] <= "2026-11"}
    if len(early) != 240 or len(daily) != 539 or set(daily) != set(ref) or min(map(len, daily.values())) < 15:
        raise ValueError("Check monthly coverage")
    rates = {}
    for k, values in daily.items():
        avg = sum(values) / len(values)
        if abs(avg - ref[k]) > Decimal("0.01"):
            raise ValueError(f"Monthly cross-check failed in {k}")
        rates[k] = float(avg)
    return {
        "initial_history": early,
        "monthly_means": rates,
        "turns": chronology(text(folder / "cycles.html"), text(folder / "bcdc.html")),
    }


def main():
    CACHE.mkdir(exist_ok=True, parents=True)
    for name, url in URLS.items():
        path = CACHE / name
        if not path.exists():
            path.write_bytes(urllib.request.urlopen(url, timeout=30).read())
    raw = json.dumps(normalize(CACHE), sort_keys=True, indent=2, allow_nan=False).encode()
    plan = ROOT / "backend/research/registry/market/CURVE-01-v1.plan.json"
    digest = hashlib.sha256(raw).hexdigest()
    if plan.exists() and digest != json.loads(plan.read_bytes())["input_sha256"]:
        raise ValueError("Source revised. Restore the frozen normalized snapshot.")
    if INPUT.exists() and INPUT.read_bytes() != raw:
        raise ValueError("Keep previous snapshot intact")
    if not INPUT.exists():
        INPUT.write_bytes(raw)
    print(digest)


if __name__ == "__main__":
    main()
