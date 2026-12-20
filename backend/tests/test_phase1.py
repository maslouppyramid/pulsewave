"""Unit and integration tests for PulseWave Phase 1 backend."""

from __future__ import annotations

import json
import math
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest

from backend.fetch_tiingo import (
    TiingoAuthError,
    _normalize_tiingo_rows,
    fetch_ticker_eod,
    generate_demo_eod,
)
from backend.packages.pkg1_elliott_wave import (
    analyze_elliott_wave,
    detect_zigzag_pivots,
    fib_extension,
    fib_retrace_ratio,
    fib_retracement,
    should_use_log_scale,
)
from backend.packages.pkg6_relative_strength import analyze_relative_strength
from backend.resample import compute_ma_hierarchy, resample_ohlcv
from backend.run_pipeline import run_pipeline


def test_resample_preserves_wicks_and_volume() -> None:
    dates = pd.bdate_range("2025-01-06", periods=10)  # 2 Mon-Fri weeks
    df = pd.DataFrame(
        {
            "open": [10, 11, 12, 13, 14, 15, 16, 17, 18, 19],
            "high": [12, 15, 13, 14, 15, 22, 18, 19, 20, 21],
            "low": [9, 10, 8, 12, 13, 14, 15, 12, 17, 18],
            "close": [11, 12, 13, 14, 14.5, 16, 17, 18, 19, 20.5],
            "volume": [100] * 10,
        },
        index=dates,
    )
    weekly = resample_ohlcv(df, "weekly")
    assert len(weekly) == 2
    assert weekly.iloc[0]["open"] == 10
    assert weekly.iloc[0]["high"] == 15
    assert weekly.iloc[0]["low"] == 8
    assert weekly.iloc[0]["close"] == 14.5
    assert weekly.iloc[0]["volume"] == 500
    assert weekly.iloc[1]["high"] == 22
    assert weekly.iloc[1]["low"] == 12


def test_fibonacci_log_vs_linear_and_two_tools() -> None:
    # Weekly always uses log scale; Daily >100% swing uses log scale; smaller Daily uses linear
    assert should_use_log_scale("weekly", 10.0, 12.0) is True
    assert should_use_log_scale("daily", 10.0, 25.0) is True
    assert should_use_log_scale("daily", 10.0, 15.0) is False

    # 2-point Retracement (linear): 10 -> 20, 50% retrace = 15
    assert math.isclose(fib_retracement(10.0, 20.0, 0.5, use_log=False), 15.0, rel_tol=1e-6)
    # 2-point Retracement (log): 10 -> 40, 50% log retrace = sqrt(400) = 20
    assert math.isclose(fib_retracement(10.0, 40.0, 0.5, use_log=True), 20.0, rel_tol=1e-6)
    assert math.isclose(fib_retrace_ratio(10.0, 40.0, 20.0, use_log=True), 0.5, rel_tol=1e-6)

    # 3-point Trend-Based Extension (linear): W1 10->20, W2 low 14, 1.618 ext = 14 + 16.18 = 30.18
    assert math.isclose(fib_extension(10.0, 20.0, 14.0, 1.618, use_log=False), 30.18, rel_tol=1e-6)
    # 3-point Trend-Based Extension (log): W1 10->20 (2x), W2 low 15, 1.0 ext = 30
    assert math.isclose(fib_extension(10.0, 20.0, 15.0, 1.0, use_log=True), 30.0, rel_tol=1e-6)


def test_tiingo_normalization_and_auth_error() -> None:
    rows = [
        {
            "date": "2026-01-02T00:00:00.000Z",
            "open": 100,
            "high": 105,
            "low": 98,
            "close": 102,
            "volume": 1000,
            "adjOpen": 50,
            "adjHigh": 52.5,
            "adjLow": 49,
            "adjClose": 51,
            "adjVolume": 2000,
        }
    ]
    df = _normalize_tiingo_rows(rows)
    assert len(df) == 1
    assert df.iloc[0]["close"] == 51.0
    assert df.iloc[0]["volume"] == 2000.0

    mock_resp = MagicMock(status_code=403, text='{"detail":"Invalid token."}')
    with patch("backend.fetch_tiingo.requests.get", return_value=mock_resp), pytest.raises(TiingoAuthError):
        fetch_ticker_eod("SPY", api_key="bad-key")


def test_pkg1_elliott_wave_variants_and_scorecards() -> None:
    oss_daily = generate_demo_eod("OSS", years=6)
    oss_weekly = resample_ohlcv(oss_daily, "weekly")
    oss_monthly = resample_ohlcv(oss_daily, "monthly")
    ma_h = compute_ma_hierarchy(oss_daily, oss_weekly, oss_monthly)

    pivots_tight = detect_zigzag_pivots(oss_daily, sensitivity="tight", timeframe="daily")
    pivots_wide = detect_zigzag_pivots(oss_daily, sensitivity="wide", timeframe="daily")
    assert len(pivots_tight) >= len(pivots_wide) >= 2

    res = analyze_elliott_wave(oss_daily, "daily", ma_h, weekly_df=oss_weekly)
    assert res.package_id == "pkg1_elliott_wave"
    assert res.variants is not None
    assert set(res.variants.keys()) == {
        "tight_strict",
        "tight_diag",
        "medium_strict",
        "medium_diag",
        "wide_strict",
        "wide_diag",
    }
    assert res.commentary is not None
    assert len(res.pre_buy_checklist) == 4
    assert [c.category for c in res.pre_buy_checklist] == [
        "Structure",
        "Momentum",
        "Levels",
        "Volume & Discipline",
    ]
    assert "entry_reaction" in res.scorecards
    assert "a_plus" in res.scorecards

    # Weekly must force log scale
    res_w = analyze_elliott_wave(oss_weekly, "weekly", ma_h)
    assert res_w.scale_mode == "log"


def test_pkg1_wave5_exhaustion_trigger() -> None:
    hymc_daily = generate_demo_eod("HYMC", years=6)
    hymc_weekly = resample_ohlcv(hymc_daily, "weekly")
    hymc_monthly = resample_ohlcv(hymc_daily, "monthly")
    ma_h = compute_ma_hierarchy(hymc_daily, hymc_weekly, hymc_monthly)

    res = analyze_elliott_wave(hymc_daily, "daily", ma_h, weekly_df=hymc_weekly)
    # Verify Wave 5 exhaustion detection works across the crafted Wave 5 exhaustion profile
    has_w5 = any(v.get("wave_phase") == "wave_5" for v in (res.variants or {}).values())
    assert has_w5
    for v in (res.variants or {}).values():
        if v.get("wave_phase") == "wave_5":
            sc = v["scorecards"]["wave5_exhaustion"]
            assert sc["total"] == 5
            if sc["threshold_alert"]:
                assert v["badge"] == "W5 Exhaustion"
                assert v["status"] == "bearish"


def test_pkg6_relative_strength_leader_vs_laggard() -> None:
    dates = pd.bdate_range("2024-01-02", periods=320)
    spy = pd.DataFrame(
        {
            "open": np.linspace(450, 500, 320),
            "high": np.linspace(452, 503, 320),
            "low": np.linspace(448, 497, 320),
            "close": np.linspace(450, 500, 320),
            "volume": 50_000_000.0,
        },
        index=dates,
    )
    leader = pd.DataFrame(
        {
            "open": np.linspace(20, 62, 320),
            "high": np.linspace(20.5, 63, 320),
            "low": np.linspace(19.5, 61, 320),
            "close": np.linspace(20, 62, 320),
            "volume": 2_000_000.0,
        },
        index=dates,
    )
    laggard = pd.DataFrame(
        {
            "open": np.linspace(50, 22, 320),
            "high": np.linspace(51, 23, 320),
            "low": np.linspace(49, 21, 320),
            "close": np.linspace(50, 22, 320),
            "volume": 1_500_000.0,
        },
        index=dates,
    )
    res_leader = analyze_relative_strength(leader, spy, "daily")
    res_laggard = analyze_relative_strength(laggard, spy, "daily")

    assert res_leader.status == "bullish"
    assert res_leader.metrics["mansfield_rs"] > 0
    assert res_laggard.status == "bearish"
    assert res_laggard.metrics["mansfield_rs"] < 0


def test_end_to_end_pipeline_demo(tmp_path: Path) -> None:
    wl = tmp_path / "watchlist.json"
    wl.write_text(json.dumps(["OSS", "ALAB", "HYMC"]), encoding="utf-8")
    out_dir = tmp_path / "data"
    index_doc = run_pipeline(watchlist_path=wl, output_dir=out_dir, years=6, demo=True)

    assert index_doc["data_source"] == "demo_synthetic"
    assert len(index_doc["tickers"]) == 3
    assert (out_dir / "index.json").exists()
    for sym in ("OSS", "ALAB", "HYMC"):
        f = out_dir / f"{sym}.json"
        assert f.exists()
        doc = json.loads(f.read_text(encoding="utf-8"))
        assert "daily" in doc["timeframes"]
        assert "weekly" in doc["timeframes"]
        assert "pkg1_elliott_wave" in doc["timeframes"]["daily"]["packages"]
        assert "pkg6_relative_strength" in doc["timeframes"]["daily"]["packages"]
        assert doc["timeframes"]["daily"]["packages"]["pkg6_relative_strength"]["metrics"]["rs_rank"] in (1, 2, 3)


def _df_from_waypoints(waypoints: list[tuple[int, float]]) -> pd.DataFrame:
    total = waypoints[-1][0] + 1
    xs = [w[0] for w in waypoints]
    ys = [w[1] for w in waypoints]
    close = np.interp(np.arange(total), xs, ys)
    dates = pd.bdate_range("2026-01-02", periods=total)
    return pd.DataFrame(
        {
            "open": close,
            "high": close * 1.01,
            "low": close * 0.99,
            "close": close,
            "volume": np.full(total, 1_000_000.0),
        },
        index=dates,
    )


def test_pkg1_anchors_new_cycle_low_and_detects_wxy() -> None:
    # Pattern like real AREC/RDW: pre-bottom low 0.78 -> bounce 1.09 -> true bottom 0.57 -> W1 1.71 -> W2 1.18
    df_post_bottom = _df_from_waypoints([
        (0, 2.95), (25, 0.78), (32, 1.09), (36, 0.57), (46, 1.71), (53, 1.18), (55, 1.24),
    ])
    ma_h = compute_ma_hierarchy(df_post_bottom, resample_ohlcv(df_post_bottom, "weekly"), resample_ohlcv(df_post_bottom, "monthly"))
    res_pb = analyze_elliott_wave(df_post_bottom, "daily", ma_h)
    assert res_pb.wave_phase == "wave_2"
    assert res_pb.badge != "W2 Invalidated"
    assert res_pb.levels.invalidation is not None and res_pb.levels.invalidation < 0.65
    assert res_pb.scale_mode == "log"  # >100% swing ($0.57 -> $1.71)

    # Pattern like real ALAB/VELO Daily: High -> A -> B -> W(C) -> X -> lower Y
    df_wxy = _df_from_waypoints([
        (0, 500.0), (20, 245.0), (45, 400.0), (65, 178.0), (75, 240.0), (85, 167.0),
    ])
    ma_h_wxy = compute_ma_hierarchy(df_wxy, resample_ohlcv(df_wxy, "weekly"), resample_ohlcv(df_wxy, "monthly"))
    res_wxy = analyze_elliott_wave(df_wxy, "daily", ma_h_wxy, include_backtest=False)
    assert res_wxy.wave_phase == "complex_wxy"
    assert res_wxy.badge == "W–X–Y Alert"


def test_pkg1_wave_history_and_walk_forward_backtest_integrity() -> None:
    # Explicit multi-cycle history: Macro C1 impulse + C2 correction + active Wave 2
    df_multi = _df_from_waypoints([
        (0, 10.0), (40, 22.0), (65, 14.0), (110, 34.0), (140, 24.0), (175, 42.0),
        (210, 22.0), (235, 31.0), (275, 15.0),
        (320, 28.0), (350, 20.0), (365, 22.5),
    ])
    ma_m = compute_ma_hierarchy(df_multi, resample_ohlcv(df_multi, "weekly"), resample_ohlcv(df_multi, "monthly"))
    res_m = analyze_elliott_wave(df_multi, "daily", ma_m, include_backtest=False)
    cycles = res_m.overlays.get("wave_cycles", [])
    assert len(cycles) >= 2
    assert cycles[-1]["status"] == "active"
    assert any(pt.get("anchor") == "start" for pt in cycles[-1]["macro_points"])
    if res_m.overlays.get("zones"):
        assert res_m.overlays["zones"][0].get("start_time") is not None

    # Walk-forward zero-lookahead integrity on 6-year demo series
    oss_demo = generate_demo_eod("OSS", years=6)
    oss_w = resample_ohlcv(oss_demo, "weekly")
    oss_m = resample_ohlcv(oss_demo, "monthly")
    ma_h = compute_ma_hierarchy(oss_demo, oss_w, oss_m)
    res = analyze_elliott_wave(oss_demo, "daily", ma_h, weekly_df=oss_w, include_backtest=True)
    assert len(res.wave_history) >= 1
    assert res.wave_history[0]["status"] == "active"
    assert "wave_cycles" in res.overlays
    assert "backtest_markers" in res.overlays

    bt = res.backtest
    assert bt is not None
    assert "Zero-lookahead" in bt["methodology"]
    for sig in bt["signals"]:
        assert sig["signal_date"] <= sig["entry_date"] <= sig["exit_date"]
        if sig["kind"] == "long":
            assert sig["invalidation"] is not None
            assert sig["entry_price"] > sig["invalidation"]


def test_load_watchlist_groups_and_flat_compat(tmp_path: Path) -> None:
    from backend.fetch_tiingo import load_watchlist, load_watchlist_groups

    grouped_file = tmp_path / "grouped.json"
    grouped_file.write_text(
        json.dumps(
            {
                "groups": [
                    {"id": "indexes", "name": "Indexes", "tickers": ["spy", "QQQ"]},
                    {"id": "space", "name": "Space", "tickers": ["RKLB", "SPY"]},
                ]
            }
        ),
        encoding="utf-8",
    )
    groups = load_watchlist_groups(grouped_file)
    assert len(groups) == 2
    assert groups[0]["tickers"] == ["SPY", "QQQ"]
    assert load_watchlist(grouped_file) == ["SPY", "QQQ", "RKLB"]

    flat_file = tmp_path / "flat.json"
    flat_file.write_text(json.dumps(["OSS", "ALAB"]), encoding="utf-8")
    flat_groups = load_watchlist_groups(flat_file)
    assert len(flat_groups) == 1
    assert flat_groups[0]["tickers"] == ["OSS", "ALAB"]


def test_pkg1_trend_gate_wave_b_guard_and_zero_volume_safety() -> None:
    # 1. Zero-volume bars must not trigger ZeroDivisionError in Wave 5 / exhaustion scoring
    hymc = generate_demo_eod("HYMC", years=6).copy()
    hymc.loc[hymc.index[-30:], "volume"] = 0.0
    hymc_w = resample_ohlcv(hymc, "weekly")
    hymc_m = resample_ohlcv(hymc, "monthly")
    ma_hymc = compute_ma_hierarchy(hymc, hymc_w, hymc_m)
    res_zv = analyze_elliott_wave(hymc, "daily", ma_hymc, include_backtest=False)
    assert res_zv.package_id == "pkg1_elliott_wave"

    # 2. Confirmed downtrend (< 50 & < 200 SMA) downgrades Wave 2 entry to neutral W2 Counter-Trend
    df_down = _df_from_waypoints([
        (0, 100.0), (195, 100.0), (212, 28.0), (224, 42.0), (234, 33.0), (237, 35.5),
    ])
    # Give strong bounce candle + volume expansion on the final bar while still below 50 & 200 SMA
    df_down.iloc[-1, df_down.columns.get_loc("open")] = 33.0
    df_down.iloc[-1, df_down.columns.get_loc("low")] = 32.2
    df_down.iloc[-1, df_down.columns.get_loc("close")] = 36.2
    df_down.iloc[-1, df_down.columns.get_loc("high")] = 36.5
    df_down.iloc[-1, df_down.columns.get_loc("volume")] = 3_500_000.0
    ma_down = compute_ma_hierarchy(
        df_down, resample_ohlcv(df_down, "weekly"), resample_ohlcv(df_down, "monthly")
    )
    assert ma_down["sma_50_d"] is not None and 36.2 < ma_down["sma_50_d"]
    assert ma_down["sma_200_d"] is not None and 36.2 < ma_down["sma_200_d"]
    res_down = analyze_elliott_wave(df_down, "daily", ma_down, include_backtest=False)
    assert res_down.wave_phase == "wave_2"
    assert res_down.status == "neutral"
    assert res_down.badge == "W2 Counter-Trend"

    # 3. Shallow pullback above 50 & 200 SMA must not fire bearish Wave B Trap
    df_bull_dip = _df_from_waypoints([
        (0, 50.0), (180, 100.0), (215, 124.0), (225, 110.0), (233, 120.0), (236, 118.5),
    ])
    ma_bull = compute_ma_hierarchy(
        df_bull_dip, resample_ohlcv(df_bull_dip, "weekly"), resample_ohlcv(df_bull_dip, "monthly")
    )
    res_bull = analyze_elliott_wave(df_bull_dip, "daily", ma_bull, include_backtest=False)
    assert res_bull.badge != "Wave B Trap"
    for variant in (res_bull.variants or {}).values():
        assert variant.get("badge") != "Wave B Trap"

    # 4. Ultra-short IPO history (< 15 bars) returns neutral Insufficient Data instead of Impulse
    df_short = _df_from_waypoints([(0, 100.0), (5, 112.0), (9, 108.0)])
    ma_short = compute_ma_hierarchy(
        df_short, resample_ohlcv(df_short, "weekly"), resample_ohlcv(df_short, "monthly")
    )
    res_short = analyze_elliott_wave(df_short, "daily", ma_short, include_backtest=False)
    assert res_short.status == "neutral"
    assert res_short.badge == "Insufficient Data"


def test_macro_geometry_overlays_and_clamping() -> None:
    from backend.packages.macro_geometry import compute_macro_geometry_overlays

    oss_d = generate_demo_eod("OSS", years=6)
    oss_w = resample_ohlcv(oss_d, "weekly")
    d_vis = [idx.strftime("%Y-%m-%d") for idx in oss_d.tail(520).index]
    w_vis = [idx.strftime("%Y-%m-%d") for idx in oss_w.tail(260).index]

    geom = compute_macro_geometry_overlays(oss_d, oss_w, d_vis, w_vis)
    for tf, vis_dates in (("daily", d_vis), ("weekly", w_vis)):
        g = geom[tf]
        assert g["available"] is True
        assert "macro_fibs" in g and "gann_fans" in g
        assert len(g["macro_fibs"]["horizontal_levels"]) >= 2
        assert len(g["macro_fibs"]["fib_fans"]) >= 1
        assert len(g["gann_fans"]) >= 1
        # Every sampled ray point must lie strictly within the visible candle date window
        min_dt, max_dt = vis_dates[0], vis_dates[-1]
        for fan in g["macro_fibs"]["fib_fans"] + g["gann_fans"]:
            for ray in fan["rays"]:
                assert len(ray["points"]) >= 2
                for pt in ray["points"]:
                    assert min_dt <= pt["time"] <= max_dt
                    assert pt["price"] > 0
        sq = g.get("gann_square", {})
        assert sq.get("available") is True
        assert any(lvl["label"] == "4/8" for lvl in sq["price_levels"])
        assert len(sq["time_lines"]) >= 2
        assert len(sq["diagonals"]) >= 2
        for diag in sq["diagonals"]:
            assert len(diag["points"]) >= 2
            for pt in diag["points"]:
                assert min_dt <= pt["time"] <= max_dt
                assert pt["price"] > 0

    # Short IPO history (< 15 bars) returns available=False gracefully
    df_tiny = _df_from_waypoints([(0, 50.0), (8, 60.0)])
    df_tiny_w = resample_ohlcv(df_tiny, "weekly")
    tiny_geom = compute_macro_geometry_overlays(
        df_tiny,
        df_tiny_w,
        [idx.strftime("%Y-%m-%d") for idx in df_tiny.index],
        [idx.strftime("%Y-%m-%d") for idx in df_tiny_w.index],
    )
    assert tiny_geom["daily"]["available"] is False
    assert tiny_geom["weekly"]["available"] is False
    assert not tiny_geom["daily"].get("gann_square", {}).get("available")
    assert not tiny_geom["weekly"].get("gann_square", {}).get("available")


def test_pkg1_timeframe_strategies_and_trade_plan() -> None:
    from backend.packages.pkg1_backtest import run_walk_forward_backtest
    from backend.packages.pkg1_elliott_wave import _evaluate_variant

    oss_d = generate_demo_eod("OSS", years=6)
    oss_w = resample_ohlcv(oss_d, "weekly")
    oss_m = resample_ohlcv(oss_d, "monthly")
    ma_h = compute_ma_hierarchy(oss_d, oss_w, oss_m)

    res_d = analyze_elliott_wave(oss_d, "daily", ma_h, weekly_df=oss_w, include_backtest=False)
    res_w = analyze_elliott_wave(oss_w, "weekly", ma_h, include_backtest=False)

    assert res_d.trade_plan is not None and res_w.trade_plan is not None
    assert "Daily" in res_d.trade_plan["strategy_profile"]
    assert "Weekly" in res_w.trade_plan["strategy_profile"]
    assert "v1.1" in res_d.trade_plan["strategy_profile"] and "v1.2" in res_w.trade_plan["strategy_profile"]
    assert res_d.trade_plan["strategy_profile"] != res_w.trade_plan["strategy_profile"]
    for tp in (res_d.trade_plan, res_w.trade_plan):
        assert "33%" in tp["exit_rule"] and "1.5R" in tp["exit_rule"] and "ATR" in tp["exit_rule"]
        assert len(tp["active_gates"]) == 4
        assert tp["primary_scenario"] and tp["alternate_scenario"]

    # Daily constructive W2 reversal above 50/200 SMA remains bullish regardless of Weekly HTF,
    # while trade_plan surfaces Weekly alignment cleanly as an advisory conviction gate
    df_w2_rev = _df_from_waypoints([
        (0, 50.0), (160, 96.0), (185, 82.0), (218, 125.0), (228, 100.0), (238, 114.0), (248, 99.0), (254, 120.0),
    ])
    df_w2_rev.iloc[-1, df_w2_rev.columns.get_loc("open")] = 113.0
    df_w2_rev.iloc[-1, df_w2_rev.columns.get_loc("low")] = 112.5
    df_w2_rev.iloc[-1, df_w2_rev.columns.get_loc("high")] = 123.5
    df_w2_rev.iloc[-1, df_w2_rev.columns.get_loc("close")] = 123.0
    df_w2_rev.iloc[-1, df_w2_rev.columns.get_loc("volume")] = 4_000_000.0
    ma_rev = compute_ma_hierarchy(df_w2_rev, resample_ohlcv(df_w2_rev, "weekly"), resample_ohlcv(df_w2_rev, "monthly"))
    htf_good = _evaluate_variant(
        df=df_w2_rev,
        timeframe="daily",
        sensitivity="medium",
        allow_diagonal_overlap=False,
        ma_hierarchy=ma_rev,
        mtf_bullish_div=False,
        include_history=True,
        include_backtest=False,
        htf_state={"above_50wma": True, "weekly_bearish": False},
    )
    htf_caution = _evaluate_variant(
        df=df_w2_rev,
        timeframe="daily",
        sensitivity="medium",
        allow_diagonal_overlap=False,
        ma_hierarchy=ma_rev,
        mtf_bullish_div=False,
        include_history=True,
        include_backtest=False,
        htf_state={"above_50wma": False, "weekly_bearish": True},
    )
    assert htf_good["status"] == "bullish"
    assert htf_caution["status"] == "bullish"
    assert htf_good["trade_plan"]["action"] == "BUY_STOP"
    gate_good = next(g for g in htf_good["trade_plan"]["active_gates"] if "HTF Weekly Alignment" in g["label"])
    gate_caution = next(g for g in htf_caution["trade_plan"]["active_gates"] if "HTF Weekly Alignment" in g["label"])
    assert gate_good["passed"] is True
    assert gate_caution["passed"] is False

    # Daily v1.1 SPY < 200 DMA suppresses Daily bullish pullback cleanly to Regime Caution (SPY<200)
    spy_bear = {"above_200d": False, "sma50_gt_200d": False, "spy_close": 480.0, "spy_sma50": 495.0, "spy_sma200": 510.0}
    daily_spy_blocked = _evaluate_variant(
        df=df_w2_rev,
        timeframe="daily",
        sensitivity="medium",
        allow_diagonal_overlap=False,
        ma_hierarchy=ma_rev,
        mtf_bullish_div=False,
        include_history=True,
        include_backtest=False,
        htf_state={"above_50wma": True, "weekly_bearish": False},
        spy_state=spy_bear,
    )
    assert daily_spy_blocked["status"] == "neutral"
    assert daily_spy_blocked["badge"] == "Regime Caution (SPY<200)"
    assert daily_spy_blocked["trade_plan"]["action"] == "WAIT_CONFIRMATION"
    spy_gate_d = next(g for g in daily_spy_blocked["trade_plan"]["active_gates"] if "SPY Market Regime" in g["label"])
    assert spy_gate_d["passed"] is False

    # Weekly W3 Breakout (POR): valid W2 hold followed by fresh close > W1 high on >= 1.2x volume;
    # Weekly requires SPY 50 > 200 DMA
    df_w3_por = _df_from_waypoints([
        (0, 20.0), (15, 36.0), (27, 25.0), (34, 34.5), (35, 37.8),
    ])
    df_w3_por.iloc[-1, df_w3_por.columns.get_loc("volume")] = 2_500_000.0
    ma_por = {"sma_50_d": None, "sma_200_d": None, "sma_50_w": 30.0, "sma_200_w": 24.0, "sma_50_m": None, "sma_200_m": None}
    por_args = {
        "df": df_w3_por,
        "timeframe": "weekly",
        "sensitivity": "medium",
        "allow_diagonal_overlap": False,
        "ma_hierarchy": ma_por,
        "mtf_bullish_div": False,
        "include_history": True,
        "include_backtest": False,
    }
    allowed = _evaluate_variant(**por_args, spy_state={"sma50_gt_200d": True})
    assert allowed["badge"] == "W3 Breakout"
    por_res = _evaluate_variant(**por_args, spy_state={"above_200d": True, "sma50_gt_200d": False})
    assert por_res["status"] == "neutral"
    assert por_res["badge"] == "Regime Caution (SPY 50<=200)"
    assert por_res["trade_plan"]["action"] == "WAIT_CONFIRMATION"
    spy_gate_w = next(g for g in por_res["trade_plan"]["active_gates"] if "SPY Macro Regime" in g["label"])
    assert spy_gate_w["passed"] is False

    # Weekly W4 EWO gate: monotonically decelerating W3 (< W1 EWO) downgrades Weekly W4 bounce to W4 Weak EWO
    df_w4_weak = _df_from_waypoints([
        (0, 10.0), (35, 10.0), (45, 24.0), (52, 16.5), (105, 32.0), (114, 24.5), (118, 28.0),
    ])
    df_w4_weak.iloc[-1, df_w4_weak.columns.get_loc("open")] = 25.0
    df_w4_weak.iloc[-1, df_w4_weak.columns.get_loc("low")] = 24.5
    df_w4_weak.iloc[-1, df_w4_weak.columns.get_loc("high")] = 29.0
    df_w4_weak.iloc[-1, df_w4_weak.columns.get_loc("close")] = 28.8
    df_w4_weak.iloc[-1, df_w4_weak.columns.get_loc("volume")] = 4_000_000.0
    ma_w4 = {"sma_50_d": None, "sma_200_d": None, "sma_50_w": 22.0, "sma_200_w": 18.0, "sma_50_m": None, "sma_200_m": None}
    w4_res = _evaluate_variant(
        df=df_w4_weak,
        timeframe="weekly",
        sensitivity="medium",
        allow_diagonal_overlap=False,
        ma_hierarchy=ma_w4,
        mtf_bullish_div=False,
        include_history=False,
        include_backtest=False,
    )
    assert w4_res["wave_phase"] == "wave_4"
    assert w4_res["status"] == "neutral"
    assert w4_res["badge"] == "W4 Weak EWO"

    # Synthetic backtest tests for v1.1:
    # 1. Daily 1-bar buy-stop + causal 2.5x ATR Chandelier runner trail (zero bar-j lookahead) + spy_timeline gate
    dates = pd.bdate_range("2025-01-02", periods=170)
    closes = np.full(170, 100.0)
    opens = np.full(170, 100.0)
    highs = np.full(170, 102.0)
    lows = np.full(170, 98.0)
    # Bar 140 fires bullish signal (high=102, inv=90, tgt=165). Bar 141 opens 101.5 & breaks 102 -> fills @ 102.0
    # Risk = 12, +1.5R = 120.0. Bar 143 hits +1.5R (high=122, close=119), setting prior peak = 122 after bar 143.
    # Bar 144 spikes high=160 intrabar (NOT usable on bar 144!) and closes 115 (> ~109 stop -> MUST HOLD).
    # Bar 145 uses updated prior peak 160 -> stop ~140 -> closes 130 -> exits on bar 145 with "Runner Trail Stop".
    highs[140] = 102.0
    opens[141] = 101.5
    highs[141] = 103.5
    lows[141] = 100.0
    closes[141] = 102.5
    highs[143] = 122.0
    closes[143] = 119.0
    highs[144] = 160.0
    lows[144] = 114.0
    closes[144] = 115.0
    highs[145] = 132.0
    closes[145] = 130.0
    df_bt = pd.DataFrame(
        {"open": opens, "high": highs, "low": lows, "close": closes, "volume": np.full(170, 1_000_000.0)},
        index=dates,
    )

    def _mock_eval(**kwargs):
        cur_t = len(kwargs["df"])
        spy_st = kwargs.get("spy_state") or {"above_200d": True}
        if cur_t == 141 and spy_st.get("above_200d", True):
            return {"status": "bullish", "badge": "W2 Reversing", "levels": {"invalidation": 90.0, "target_zone": [165.0]}}
        return {"status": "neutral", "badge": "Trend Digesting", "levels": {"invalidation": 90.0, "target_zone": [165.0]}}

    bt = run_walk_forward_backtest(
        df_bt, "daily", "medium", False, _mock_eval,
        spy_timeline={"d_dates": [dates[0].strftime("%Y-%m-%d")], "d_above_200": [True], "d_50_gt_200": [True]},
    )
    assert bt["summary"]["long_trades"] == 1
    sig = bt["signals"][0]
    assert sig["entry_price"] == 102.0
    assert sig["outcome"] == "Runner Trail Stop"
    assert sig["exit_date"] == dates[145].strftime("%Y-%m-%d")
    assert sig["return_pct"] > 20.0
    assert bt["methodology"].startswith("Zero-lookahead")

    # Point-in-time SPY < 200 DMA suppresses signal on bar 140 in backtest
    bt_blocked = run_walk_forward_backtest(
        df_bt, "daily", "medium", False, _mock_eval,
        spy_timeline={"d_dates": [dates[0].strftime("%Y-%m-%d"), dates[140].strftime("%Y-%m-%d")], "d_above_200": [True, False], "d_50_gt_200": [True, False]},
    )
    assert bt_blocked["summary"]["long_trades"] == 0

    # 2. Weekly uncapped 3.0x ATR runner ignores raw Fib target after +1.5R scale and rides trend
    w_dates = pd.date_range("2024-01-05", periods=70, freq="W-FRI")
    w_o = np.full(70, 100.0)
    w_h = np.full(70, 102.0)
    w_lo = np.full(70, 98.0)
    w_c = np.full(70, 100.0)
    # Signal bar 45 -> entry bar 46 open 100 (inv=90, tgt=116). +1.5R = 115. Bar 48 reaches 125 (> 116 raw Fib target!)
    # Weekly runner ignores 116 Fib target, rides to 145 on bar 50, and exits via Runner Trail Stop on bar 52.
    w_o[48], w_h[48], w_lo[48], w_c[48] = 120.0, 125.0, 118.0, 124.0
    w_o[49], w_h[49], w_lo[49], w_c[49] = 124.0, 135.0, 123.0, 133.0
    w_o[50], w_h[50], w_lo[50], w_c[50] = 133.0, 145.0, 132.0, 142.0
    w_o[51], w_h[51], w_lo[51], w_c[51] = 141.0, 143.0, 137.0, 138.0
    w_o[52], w_h[52], w_lo[52], w_c[52] = 135.0, 136.0, 108.0, 110.0
    df_wb = pd.DataFrame(
        {"open": w_o, "high": w_h, "low": w_lo, "close": w_c, "volume": np.full(70, 1_000_000.0)},
        index=w_dates,
    )

    def _mock_w_eval(**kwargs):
        cur_t = len(kwargs["df"])
        if cur_t == 46:
            return {"status": "bullish", "badge": "W2 Reversing", "levels": {"invalidation": 90.0, "target_zone": [116.0]}}
        return {"status": "neutral", "badge": "Trend Digesting", "levels": {"invalidation": 90.0, "target_zone": [116.0]}}

    bt_w = run_walk_forward_backtest(df_wb, "weekly", "medium", False, _mock_w_eval)
    assert bt_w["summary"]["long_trades"] == 1
    sig_w = bt_w["signals"][0]
    assert sig_w["outcome"] == "Runner Trail Stop"
    assert sig_w["exit_date"] == w_dates[52].strftime("%Y-%m-%d")
    assert sig_w["return_pct"] > 11.5










def test_v12_warning_boundaries_and_spy_dates():
    from backend.packages.pkg1_backtest import spy_state_as_of
    from backend.packages.pkg1_elliott_wave import _w5_confirmed, _wave_b_confirmed

    assert not _w5_confirmed(10, 10, True, True)
    assert not _w5_confirmed(9, 10, False, False)
    assert _w5_confirmed(9, 10, True, False)
    assert _w5_confirmed(9, 10, False, True)
    assert not _wave_b_confirmed(10, 10, {})
    assert _wave_b_confirmed(9, 10, {})
    assert _wave_b_confirmed(11, 10, {"above_200d": False})
    timeline = {"d_dates": ["2026-01-02", "2026-01-05"], "d_above_200": [True, False],
                "d_50_gt_200": [False, True]}
    assert not spy_state_as_of(timeline, "2026-01-04")["sma50_gt_200d"]
    assert spy_state_as_of(timeline, "2026-01-05")["sma50_gt_200d"]
