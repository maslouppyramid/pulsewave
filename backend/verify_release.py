"""Check a local or deployed dashboard release against the configured watchlist."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import requests

from backend.fetch_tiingo import load_watchlist
from backend.packages.catalog import PACKAGES, summarize
from backend.snapshot import expected_session, metadata

ROOT = Path(__file__).resolve().parents[1]
PAGES = "https://maslouppyramid.github.io/pulsewave/data/"


def verify(read, symbols, expected: str) -> None:
    index = read("index")
    snap = index["snapshot"]
    if index["data_source"] != "tiingo" or snap["through"] != expected:
        raise ValueError(f"Expected Tiingo through {expected}, got {index['data_source']} through {snap['through']}")
    model = metadata(expected, revision=snap["revision"])
    if not snap["id"] or any(snap[key] != model[key] for key in ("schema", "calendar", "next_close", "packages")):
        raise ValueError("Unexpected Package or snapshot metadata")
    if index["watchlist"] != symbols or [r["ticker"] for r in index["tickers"]] != symbols:
        raise ValueError("Watchlist and index differ")

    def check(row):
        ticker = row["ticker"]
        payload = read(ticker)
        if payload["snapshot"] != snap or payload["data_source"] != "tiingo":
            raise ValueError(f"Mixed releases at {ticker}")
        if row["last_bar_date"] != expected or any(
            row[k] != payload[k] for k in ("ticker", "price", "change_pct", "last_bar_date", "group_id")
        ):
            raise ValueError(f"Index mismatch at {ticker}")
        for tf in ("daily", "weekly"):
            view = payload["timeframes"][tf]
            times = [bar["time"] for bar in view["candles"]]
            if times != sorted(set(times)) or times[-1] > expected or (tf == "daily" and times[-1] != expected):
                raise ValueError(f"Bar mismatch at {ticker} {tf}")
            eligible = {k for k, spec in PACKAGES.items() if tf in spec.timeframes}
            if set(view["packages"]) != eligible or summarize(view["packages"]) != row["timeframes"][tf]["packages"]:
                raise ValueError(f"Package mismatch at {ticker} {tf}")
            rank = view["packages"]["pkg6_relative_strength"]["metrics"]["rs_rank"]
            if not 1 <= rank <= len(symbols):
                raise ValueError(f"Invalid relative strength rank for {ticker} {tf}")

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(check, index["tickers"]))
    print(f"Verified {len(symbols)} tickers through {expected} in snapshot {snap['id']} ({snap['revision']})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", action="store_true", help="Verify the published files instead of the local build")
    parser.add_argument("--through", help="Override the expected market date for an explicitly historical replay")
    args = parser.parse_args()

    def read(name):
        if args.pages:
            response = requests.get(f"{PAGES}{name}.json", timeout=30)
            response.raise_for_status()
            return response.json()
        return json.loads((ROOT / "frontend/public/data" / f"{name}.json").read_bytes())

    verify(read, load_watchlist(ROOT / "watchlist.json"), args.through or expected_session(datetime.now(UTC)))
