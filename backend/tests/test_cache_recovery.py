from datetime import date
from unittest.mock import Mock

import pytest

from backend import fetch_tiingo as tiingo
from backend import run_pipeline as pipeline


@pytest.fixture
def api(monkeypatch):
    response = Mock(status_code=200)
    response.json.return_value = [{"date": "2026-12-17", "open": 5, "close": 6, "high": 7, "low": 4, "volume": 100}]
    get = Mock(return_value=response)
    monkeypatch.setattr(tiingo.requests, "get", get)
    return get


@pytest.mark.parametrize("next_day, expected", [(False, 29), (True, 45)])
def test_cold_start(tmp_path, api, monkeypatch, next_day, expected):
    symbols = ["SPY", *(f"T{i}" for i in range(73))]

    def fetch(limit):
        return tiingo.fetch_universe_eod(symbols, api_key="test", cache_dir=tmp_path, pause_seconds=0, max_fetches=limit)

    with pytest.raises(tiingo.CacheWarmupPending, match="45/74"):
        fetch(45)
    assert api.call_count == len(list(tmp_path.glob("*.json"))) == 45
    with pytest.raises(tiingo.CacheWarmupPending):
        fetch(0)
    assert api.call_count == 45
    api.reset_mock()
    if next_day:
        monkeypatch.setattr(tiingo, "date", Mock(today=lambda: date.fromordinal(date.today().toordinal() + 1)))
    assert list(fetch(45)) == symbols
    assert api.call_count == expected
    assert list(fetch(0)) == symbols
    assert api.call_count == expected


def test_throttle_resume(tmp_path, api):
    ok = api.return_value
    api.side_effect = [ok, Mock(status_code=429), ok, ok]
    args = {"api_key": "test", "cache_dir": tmp_path, "pause_seconds": 0, "max_fetches": 45}
    with pytest.raises(tiingo.CacheWarmupPending, match="429"):
        tiingo.fetch_universe_eod(["SPY", "A", "B"], **args)
    assert api.call_count == 2
    assert list(tiingo.fetch_universe_eod(["SPY", "A", "B"], **args)) == ["SPY", "A", "B"]
    assert api.call_count == 4


def test_actions_preserves_dashboard(tmp_path, monkeypatch, capsys):
    index = tmp_path / "index.json"
    index.write_text("previous")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(pipeline.sys, "argv", ["sync", "--max-fetches", "45", "--output-dir", str(tmp_path)])
    fetch = Mock(side_effect=tiingo.CacheWarmupPending("45/74"))
    monkeypatch.setattr(pipeline, "fetch_universe_eod", fetch)
    pipeline.main()
    assert "::warning::45/74" in capsys.readouterr().out
    assert index.read_text() == "previous"
    fetch.side_effect = tiingo.TiingoAuthError("invalid")
    with pytest.raises(tiingo.TiingoAuthError):
        pipeline.main()


def test_retry_by_session_instead_of_filename(tmp_path, api):
    opts = {"api_key": "test", "cache_dir": tmp_path, "pause_seconds": 0, "max_fetches": 1}
    tiingo.fetch_universe_eod(["SPY"], **opts, target_session="2026-12-17")
    api.return_value.json.return_value[0]["date"] = "2026-12-18"
    updated = tiingo.fetch_universe_eod(["SPY"], **opts, target_session="2026-12-18")
    assert updated["SPY"].index[-1].day == 18
    assert api.call_count == 2
    next(tmp_path.glob("SPY_*.json")).rename(tmp_path / "SPY_2026-12-18.json")
    tiingo.fetch_universe_eod(["SPY"], **opts, target_session="2026-12-18")
    assert api.call_count == 2
