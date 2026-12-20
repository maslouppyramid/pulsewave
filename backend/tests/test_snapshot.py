import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pytest

from backend.fetch_tiingo import CacheWarmupPending, fetch_universe_eod
from backend.packages.catalog import PACKAGES
from backend.research.registry import load_champions
from backend.snapshot import check_feed, closed_weeks, expected_session, metadata, publish


def test_exchange_boundaries():
    assert expected_session(datetime(2026, 12, 20, tzinfo=UTC)) == "2026-12-18"
    assert expected_session(datetime(2026, 12, 24, 17, 59, tzinfo=UTC)) == "2026-12-23"
    assert expected_session(datetime(2026, 12, 25, 20, tzinfo=UTC)) == "2026-12-24"
    weeks = pd.DataFrame({"close": [1, 2]}, index=pd.to_datetime(["2026-12-18", "2026-12-25"]))
    assert len(closed_weeks(weeks, pd.Timestamp("2026-12-23"))) == 1
    assert closed_weeks(weeks, pd.Timestamp("2026-12-24")).index[-1] == pd.Timestamp("2026-12-24")
    assert metadata("2026-12-24")["next_close"].startswith("2026-12-28")


def test_versions():
    for tf in ("daily", "weekly"):
        assert PACKAGES["pkg1_elliott_wave"].version == load_champions()[tf]["version"]


def test_stale_benchmark_missing_ticker_and_budget(tmp_path):
    frame = pd.DataFrame({"low": [1], "volume": [10]}, index=pd.to_datetime(["2026-12-18"]))
    stale = frame.rename(index={frame.index[0]: pd.Timestamp("2026-12-17")})
    check_feed({"SPY": frame, "A": frame}, ["A"], "2026-12-18")
    with pytest.raises(CacheWarmupPending, match="SPY, B"):
        check_feed({"SPY": stale, "A": frame}, ["A", "B"], "2026-12-18")
    with pytest.raises(CacheWarmupPending):
        fetch_universe_eod(["A"], cache_dir=tmp_path, max_fetches=0)


def test_failed_stage_preserves_previous_index_and_tickers(tmp_path: Path):
    last = "2026-12-18"
    index = {
        "data_source": "tiingo",
        "watchlist": ["A", "B"],
        "eligible_packages": {},
        "tickers": [{"ticker": t, "last_bar_date": last} for t in ("A", "B")],
    }
    data = {"ticker": "A", "last_bar_date": last, "data_source": "tiingo", "timeframes": {}}
    for tf in ("daily", "weekly"):
        data["timeframes"][tf] = {"candles": [{"time": last}], "packages": dict.fromkeys(PACKAGES)}
        index["eligible_packages"][tf] = list(PACKAGES)
    for name in ("index.json", "A.json"):
        (tmp_path / name).write_text("original")
    with pytest.raises(ValueError):
        publish(tmp_path, index, {"A": data, "B": dict(data, ticker="B", price=float("nan"))}, metadata(last))
    assert all(p.read_text() == "original" for p in tmp_path.iterdir())
    publish(tmp_path, index, {"A": data, "B": dict(data, ticker="B")}, metadata(last))
    assert all(json.loads(p.read_text())["snapshot"] == index["snapshot"] for p in tmp_path.iterdir())
