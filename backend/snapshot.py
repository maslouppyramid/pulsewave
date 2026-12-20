"""Publication checks for the current US-listed EOD universe."""

import json
import os
import subprocess
import tempfile
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

import exchange_calendars as xcals
import numpy as np
import pandas as pd

from backend.fetch_tiingo import CacheWarmupPending
from backend.packages.catalog import PACKAGES


@lru_cache(maxsize=1)
def calendar():
    return xcals.get_calendar("XNYS")


def expected_session(now: datetime) -> str:
    closes = calendar().schedule["close"]
    if now >= closes.iloc[-1] or now < closes.iloc[0]:
        raise ValueError("Date outside XNYS calendar")
    return closes.index[closes.searchsorted(pd.Timestamp(now), side="right") - 1].date().isoformat()


def check_feed(frames: dict, symbols: list[str], expected: str) -> None:
    pending = []
    for symbol in dict.fromkeys(["SPY", *symbols]):
        df = frames.get(symbol)
        if df is None or df.empty or df.index[-1].date().isoformat() != expected:
            pending.append(symbol)
            continue
        if (
            not df.index.is_unique
            or not df.index.is_monotonic_increasing
            or not np.isfinite(df.to_numpy()).all()
            or (df.low <= 0).any()
            or (df.volume < 0).any()
        ):
            raise ValueError(f"Invalid history for {symbol}")
    if pending:
        raise CacheWarmupPending(f"Missing closed session {expected} for {', '.join(pending)}.")


def closed_weeks(weekly: pd.DataFrame, through: pd.Timestamp) -> pd.DataFrame:
    """Exclude the open week. On a Friday holiday use the actual closing session."""
    if weekly.empty or weekly.index[-1] <= through:
        return weekly
    if len(calendar().sessions_in_range(through + pd.Timedelta(days=1), weekly.index[-1])):
        return weekly.iloc[:-1]
    return weekly.rename(index={weekly.index[-1]: through})


def metadata(last_bar: str, revision: str | None = None) -> dict:
    if not revision:
        revision = (
            os.getenv("GITHUB_SHA")
            or subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=Path(__file__).parent,
                check=False,
                capture_output=True,
                text=True,
            ).stdout.strip()
            or "unknown"
        )
    cal = calendar()
    session = cal.date_to_session(last_bar, direction="previous")
    return {
        "schema": 2,
        "id": uuid4().hex,
        "revision": revision,
        "calendar": "XNYS",
        "through": last_bar,
        "next_close": cal.session_close(cal.next_session(session)).isoformat(),
        "packages": {
            key: {"name": spec.name, "version": spec.version, "timeframes": list(spec.timeframes)}
            for key, spec in PACKAGES.items()
        },
    }


def publish(output: Path, index: dict, payloads: dict, snapshot: dict) -> None:
    """Validate and serialize everything before replacing files. Git publishes a single commit."""
    symbols = index["watchlist"]
    rows = {r["ticker"]: r for r in index["tickers"]}
    if not symbols or set(symbols) != set(payloads) or set(rows) != set(symbols):
        raise ValueError("Incomplete snapshot")
    if (
        index["data_source"] != "tiingo"
        and output.resolve() == Path(__file__).resolve().parents[1] / "frontend/public/data"
    ):
        raise ValueError("Demo data requires a separate --output-dir")
    index["snapshot"] = snapshot
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp)
        for symbol in symbols:
            data = payloads[symbol]
            if (
                data["ticker"] != symbol
                or data["data_source"] != index["data_source"]
                or data["last_bar_date"] != rows[symbol]["last_bar_date"]
                or data["last_bar_date"] != snapshot["through"]
            ):
                raise ValueError(f"Inconsistent snapshot for {symbol}")
            for tf in ("daily", "weekly"):
                view = data["timeframes"][tf]
                end = view["candles"][-1]["time"]
                if (tf == "daily" and end != snapshot["through"]) or (
                    index["data_source"] == "tiingo" and end > snapshot["through"]
                ):
                    raise ValueError(f"Inconsistent {tf} candle for {symbol}")
                if set(view["packages"]) != set(index["eligible_packages"][tf]):
                    raise ValueError(f"Incomplete Packages for {symbol}")
            data["snapshot"] = snapshot
            (stage / f"{symbol}.json").write_text(json.dumps(data, separators=(",", ":"), allow_nan=False))
        (stage / "index.json").write_text(json.dumps(index, indent=2, allow_nan=False))
        for symbol in [*symbols, "index"]:
            name = f"{symbol}.json"
            (stage / name).replace(output / name)
