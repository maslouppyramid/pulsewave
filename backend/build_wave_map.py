"""Prepare closed-week wave counts in the disposable Pages build. No network or new packages."""

import json
import os
from pathlib import Path

from backend.packages.pkg1_map import VERSION, attach_counts


def build(folder):
    def read(key):
        return json.loads((folder / f"{key}.json").read_bytes())

    index = read("index")
    snapshot = index["snapshot"]
    symbols = index["watchlist"]
    if not symbols or "SPY" not in symbols or [r["ticker"] for r in index["tickers"]] != symbols:
        raise ValueError("Missing reference or mismatched index")
    data = {}
    for symbol in symbols:
        if not symbol.replace("-", "").replace(".", "").isalnum():
            raise ValueError("Invalid ticker")
        data[symbol] = row = read(symbol)
        if row["ticker"] != symbol or row["snapshot"] != snapshot or row["last_bar_date"] != snapshot["through"]:
            raise ValueError(f"Mixed snapshot for {symbol}")
        if row["timeframes"]["weekly"]["candles"][-1]["time"] > snapshot["through"]:
            raise ValueError(f"Open week for {symbol}")

    attach_counts(index, data, "pkg1_elliott_wave")
    for r in index["tickers"]:
        for tf in ("weekly", "daily"):
            expected = r["timeframes"][tf]["wave_count"]
            v = data[r["ticker"]]["timeframes"][tf]["packages"]["pkg1_elliott_wave"]["variants"]
            if any(
                k not in v["medium_strict"]["wave_map"] or v["medium_strict"]["wave_map"][k] != value
                for k, value in expected.items()
            ):
                raise ValueError("Index and count disagree")

    revision = os.environ.get("GITHUB_SHA", snapshot["revision"])
    # Cache key separates calculated charts from the last complete source snapshot.
    release = {
        **snapshot,
        "source_snapshot": snapshot["id"],
        "revision": revision,
        "id": f"{snapshot['id']}-ew{VERSION}-{revision[:10]}",
    }
    for name, payload in {"index": index, **data}.items():
        payload["snapshot"] = release
        (folder / f"{name}.json").write_text(json.dumps(payload, separators=(",", ":"), allow_nan=False))
    print(f"Verified {len(data)} Elliott maps through {snapshot['through']}.")


if __name__ == "__main__":
    build(Path(__file__).resolve().parent.parent / "frontend/dist/data")
