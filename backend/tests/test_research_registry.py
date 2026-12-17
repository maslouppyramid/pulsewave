"""Unit & governance regression tests for PulseWave Research Registry and Challenger Lab."""

from __future__ import annotations

import bisect
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from backend.fetch_tiingo import load_watchlist_groups
from backend.research.challenger_lab import _simulate_challenger_trade
from backend.research.registry import (
    CHAMPIONS_PATH,
    EXPERIMENTS_PATH,
    LOG_PATH,
    UNIVERSE_PATH,
    check_dev_gate,
    check_holdout_gate,
    evaluate_promotion_gate,
    load_champions,
    load_experiments,
    record_experiment,
)
from backend.research.wave2_lab import (
    compute_ao,
    compute_causal_fractals,
    compute_dtosc,
    compute_echo_checks,
    detect_bw_fractal_pivots,
    detect_local_atr_pivots,
    detect_zigzag_pivots_fast,
)
from backend.resample import (
    compute_atr,
    compute_ema,
    compute_macd,
    compute_rsi,
    compute_sma,
    resample_ohlcv,
)

ROOT_DIR = Path(__file__).resolve().parents[2]


def test_universe_split_integrity() -> None:
    uni = json.loads(UNIVERSE_PATH.read_text(encoding="utf-8"))
    splits = uni["splits"]
    dev = splits["dev"]
    holdout = splits["holdout"]

    assert len(dev) == 90
    assert len(holdout) == 89
    assert len(set(dev)) == 90
    assert len(set(holdout)) == 89
    assert not (set(dev) & set(holdout)), "Dev and Holdout must be disjoint"

    wl_syms = {str(s).upper() for g in load_watchlist_groups(ROOT_DIR / "watchlist.json") for s in g["tickers"]}
    assert not ((set(dev) | set(holdout)) & wl_syms), "Dev/Holdout must not overlap watchlist.json"

    dev_set = set(dev)
    ho_set = set(holdout)
    for bucket in uni["buckets"]:
        b_syms = {str(s).upper() for s in bucket["tickers"] if str(s).upper() in (dev_set | ho_set)}
        b_dev = len(b_syms & dev_set)
        b_ho = len(b_syms & ho_set)
        assert abs(b_dev - b_ho) <= 1, f"Unbalanced split in bucket {bucket['id']}: dev={b_dev}, ho={b_ho}"


def test_registry_files_and_anti_peeking(tmp_path: Path) -> None:
    assert CHAMPIONS_PATH.exists(), f"Missing {CHAMPIONS_PATH}; run challenger_lab.py --init-registry"
    assert EXPERIMENTS_PATH.exists(), f"Missing {EXPERIMENTS_PATH}"
    assert LOG_PATH.exists(), f"Missing {LOG_PATH}"

    champs = load_champions()
    assert "weekly" in champs and "daily" in champs
    assert champs["weekly"]["version"] == "v1.1"
    assert champs["daily"]["version"] == "v1.1"
    assert champs["weekly"]["git_tag"] == "pkg1-champion-v1.1"
    assert champs["daily"]["git_tag"] == "pkg1-champion-v1.1"

    exps = load_experiments()
    keys = [(e["exp_id"], e["timeframe"]) for e in exps]
    assert len(keys) == len(set(keys)), "Duplicate (exp_id, timeframe) found in experiments.jsonl"

    # Verify v1.1 Champion + Wave 2 Track 2 and Track 3 experiments are recorded cleanly for both timeframes
    for tf in ("weekly", "daily"):
        assert ("R2_CHAMPION_V1_1", tf) in keys
        assert ("R2_T2_01_NEoWave_W3_Velocity", tf) in keys
        assert ("R2_T2_06_Pivot_LocalATR_30", tf) in keys
        assert ("R2_T3_01_Miner_DTosc_Cross", tf) in keys
        assert ("R2_T3_06_Ablate_NoCandle", tf) in keys
        assert ("R2_T3_14_Score_7Check_Ge3", tf) in keys

    for row in exps:
        if not row.get("evaluated_holdout", False):
            assert row.get("holdout") is None, f"Anti-peeking violation on {row['exp_id']} ({row['timeframe']})"

    log_txt = LOG_PATH.read_text(encoding="utf-8")
    assert "pkg1-champion-v1.1" in log_txt

    # Verify duplicate-key rejection on record_experiment(..., overwrite=False)
    tmp_ledger = tmp_path / "experiments.jsonl"
    record_experiment({"exp_id": "X1", "timeframe": "daily", "verdict": "TEST"}, path=tmp_ledger)
    with pytest.raises(ValueError, match="Duplicate experiment key"):
        record_experiment({"exp_id": "X1", "timeframe": "daily", "verdict": "DUP"}, overwrite=False, path=tmp_ledger)


def test_promotion_gate_rules() -> None:
    champ_dev = {"n": 1000, "pf": 2.00, "cohort_sharpe": 1.50, "avg_r": 0.20}
    champ_bear = {"n": 100, "pf": 1.20}

    # Passing Dev candidate
    cand_ok = {"n": 750, "pf": 2.12, "cohort_sharpe": 1.52, "avg_r": 0.24}
    passed, _ = check_dev_gate(
        champ_dev,
        cand_ok,
        {"n": 350, "pf": 1.90},
        {"n": 400, "pf": 2.25},
        champ_bear,
        {"n": 80, "pf": 1.25},
    )
    assert passed is True

    # Rejects low frequency (< 60% of Champion n)
    cand_low_n = {"n": 550, "pf": 2.50, "cohort_sharpe": 1.80, "avg_r": 0.30}
    passed_n, reasons_n = check_dev_gate(
        champ_dev, cand_low_n, {"n": 250, "pf": 2.2}, {"n": 300, "pf": 2.6}, champ_bear, {"n": 60, "pf": 1.4}
    )
    assert passed_n is False
    assert any("60%" in r for r in reasons_n)

    # Rejects decade collapse (< 1.15 PF)
    passed_dec, reasons_dec = check_dev_gate(
        champ_dev, cand_ok, {"n": 350, "pf": 1.10}, {"n": 400, "pf": 2.50}, champ_bear, {"n": 80, "pf": 1.30}
    )
    assert passed_dec is False
    assert any("1.15" in r for r in reasons_dec)

    # Holdout rejects Bear PF regression > 0.05
    ho_fail, reasons_ho = check_holdout_gate(
        champ_dev,
        cand_ok,
        {"n": 350, "pf": 2.00},
        {"n": 400, "pf": 2.20},
        champ_bear,
        {"n": 80, "pf": 1.10},
    )
    assert ho_fail is False
    assert any("Bear PF regression" in r for r in reasons_ho)

    # Holdout wrapper passes when Bear is healthy and PF & cSh beat Champion
    ho_pass, _ = evaluate_promotion_gate(
        {"holdout": champ_dev, "holdout_is": {"n": 500, "pf": 1.9}, "holdout_oos": {"n": 500, "pf": 2.1}, "holdout_bear": champ_bear},
        {"holdout": cand_ok, "holdout_is": {"n": 350, "pf": 2.0}, "holdout_oos": {"n": 400, "pf": 2.2}, "holdout_bear": {"n": 80, "pf": 1.25}},
        "holdout",
    )
    assert ho_pass is True


def test_challenger_trade_simulator_causal_rules() -> None:
    n = 30
    opens = np.full(n, 100.0)
    highs = np.full(n, 101.0)
    lows = np.full(n, 99.0)
    closes = np.full(n, 100.0)
    atr14 = np.full(n, 4.0)
    ema20 = np.full(n, 98.0)
    dates = [f"2026-01-{i + 1:02d}" for i in range(n)]

    # 1. Causal ATR(2.5x) Chandelier trail must NOT use bar j's own high on bar j:
    # Signal bar t=2, entry open[3]=100, inv=90 (risk=10, +1.5R=115).
    # Bar 5 hits +1.5R scale at 115 (high=116, close=114), setting prior peak = 116 after bar 5.
    # Bar 6 spikes high=150 intrabar (NOT usable on bar 6!) and closes at 107.
    # Trail stop on bar 6 = max(100, 116 - 2.5*4) = 106 -> close 107 MUST HOLD!
    # Lookahead bug would wrongly compute 150 - 10 = 140 and stop out on bar 6.
    # Bar 7 then updates prior peak=150 -> trail stop = 140 -> close 135 exits cleanly on bar 7.
    highs[5] = 116.0
    closes[5] = 114.0
    highs[6] = 150.0
    closes[6] = 107.0
    highs[7] = 136.0
    closes[7] = 135.0
    tr_atr = _simulate_challenger_trade(
        opens, highs, lows, closes, dates,
        t=2, inv_price=90.0, tgt_price=125.0, long_horizon=20,
        atr14=atr14, ema20=ema20, partial_15r_be=True,
        runner_trail="atr25", uncap_3r=True, ignore_fib_target_on_runner=True,
    )
    assert tr_atr is not None
    assert tr_atr["outcome"] == "Runner Trail Stop"
    assert tr_atr["exit_idx"] == 7, f"Expected exit at bar 7 (no bar-6 lookahead), got bar {tr_atr['exit_idx']}"
    expected_ret = 0.33 * 15.0 + 0.67 * 35.0
    assert abs(tr_atr["return_pct"] - expected_ret) < 0.05

    # 2. EMA20 runner trail exits below EMA20 when EMA20 > entry
    ema20_tr = np.full(n, 98.0)
    ema20_tr[6] = 112.0
    tr_ema = _simulate_challenger_trade(
        opens, highs, lows, closes, dates,
        t=2, inv_price=90.0, tgt_price=125.0, long_horizon=20,
        atr14=atr14, ema20=ema20_tr, partial_15r_be=True,
        runner_trail="ema20", uncap_3r=True, ignore_fib_target_on_runner=True,
    )
    assert tr_ema is not None
    assert tr_ema["outcome"] == "Runner Trail Stop"
    assert tr_ema["exit_idx"] == 6  # closes[6]=107 < ema20[6]=112

    # 3. ATR stop buffer saves close slightly below raw inv=90 (atr=4 * 0.5 = 2 -> eff_inv=88)
    o2 = np.full(n, 100.0)
    h2 = np.full(n, 101.0)
    l2 = np.full(n, 99.0)
    c2 = np.full(n, 100.0)
    c2[5] = 89.0  # Below raw inv 90, above buffered 88
    l2[5] = 88.5
    h2[8] = 135.0  # Hits target 130
    tr_no_buf = _simulate_challenger_trade(o2, h2, l2, c2, dates, t=2, inv_price=90.0, tgt_price=130.0, long_horizon=20, atr14=atr14)
    tr_buf = _simulate_challenger_trade(o2, h2, l2, c2, dates, t=2, inv_price=90.0, tgt_price=130.0, long_horizon=20, atr14=atr14, atr_stop_buf_mult=0.5)
    assert tr_no_buf is not None and tr_no_buf["outcome"] == "Invalidated (Close)"
    assert tr_buf is not None and "Target Hit" in tr_buf["outcome"]

    # 4. Min R:R filter skips 1.5 R:R setup when min_rr=2.0 and keeps it when min_rr=1.5
    o3 = np.full(n, 100.0)
    h3 = np.full(n, 101.0)
    l3 = np.full(n, 99.0)
    c3 = np.full(n, 100.0)
    # entry_est = 100, inv = 90 (risk=10), tgt = 115 -> R:R = 1.5
    assert _simulate_challenger_trade(o3, h3, l3, c3, dates, t=2, inv_price=90.0, tgt_price=115.0, long_horizon=10, min_rr=2.0) is None
    assert _simulate_challenger_trade(o3, h3, l3, c3, dates, t=2, inv_price=90.0, tgt_price=115.0, long_horizon=10, min_rr=1.5) is not None


def _make_synthetic_ohlcv(n: int = 120) -> pd.DataFrame:
    rng = np.random.default_rng(20261217)
    idx = pd.bdate_range("2025-01-02", periods=n)
    t_ax = np.arange(n, dtype=float)
    wave = 100.0 + 0.35 * t_ax + 8.0 * np.sin(t_ax / 5.0) + 4.0 * np.cos(t_ax / 3.0)
    noise = rng.normal(0.0, 0.9, size=n)
    closes = np.maximum(20.0, wave + noise)
    opens = closes + rng.normal(0.0, 0.6, size=n)
    spread = np.abs(rng.normal(1.8, 0.7, size=n)) + 0.5
    highs = np.maximum(opens, closes) + spread
    lows = np.maximum(1.0, np.minimum(opens, closes) - spread)
    vols = 1_000_000.0 * (1.0 + 0.5 * np.sin(t_ax / 4.0) ** 2 + np.abs(rng.normal(0.2, 0.3, size=n)))
    return pd.DataFrame(
        {"open": opens, "high": highs, "low": lows, "close": closes, "volume": vols},
        index=idx,
    )


def test_wave2_indicators_causal_invariance() -> None:
    df_full = _make_synthetic_ohlcv(120)
    df_cut = df_full.iloc[:81]
    t = 80

    def _run_all(df: pd.DataFrame) -> dict[str, object]:
        o = df["open"].to_numpy(dtype=float)
        h = df["high"].to_numpy(dtype=float)
        lo = df["low"].to_numpy(dtype=float)
        c = df["close"].to_numpy(dtype=float)
        v = df["volume"].to_numpy(dtype=float)
        atr = compute_atr(df, 14).to_numpy(dtype=float)
        rsi = compute_rsi(df["close"], 14).to_numpy(dtype=float)
        ema9 = compute_ema(df["close"], 9).to_numpy(dtype=float)
        ema21 = compute_ema(df["close"], 21).to_numpy(dtype=float)
        ml, ms, _ = compute_macd(df["close"])
        sma50 = compute_sma(df["close"], 50).to_numpy(dtype=float)
        sma200 = compute_sma(df["close"], 200).to_numpy(dtype=float)

        sk13, sd13 = compute_dtosc(c, 13, 8, 5, 5)
        sk8, sd8 = compute_dtosc(c, 8, 5, 3, 3)
        ao = compute_ao(h, lo)
        frac = compute_causal_fractals(h, lo, c)
        echo = compute_echo_checks(
            o, h, lo, c, v, rsi, ema9, ema21,
            ml.to_numpy(dtype=float), ms.to_numpy(dtype=float), sma50, sma200,
        )
        return {
            "atr": atr,
            "sk13": sk13,
            "sd13": sd13,
            "sk8": sk8,
            "sd8": sd8,
            "ao": ao,
            "frac": frac,
            "echo": echo,
            "o": o,
            "h": h,
            "lo": lo,
            "c": c,
        }

    r_cut = _run_all(df_cut)
    r_full = _run_all(df_full)

    # DTosc exact equality at bar t=80 (df[:81] vs df[:120])
    for key in ("sk13", "sd13", "sk8", "sd8"):
        v_cut = r_cut[key][t]
        v_full = r_full[key][t]
        assert np.isclose(v_cut, v_full, equal_nan=True), f"Lookahead leak in {key}"

    # AO scalar and boolean signals identical at bar t=80
    ao_cut = r_cut["ao"]
    ao_full = r_full["ao"]
    assert np.isclose(ao_cut["ao"][t], ao_full["ao"][t], equal_nan=True)
    for bkey in ("ao_turn_up", "ao_saucer", "ao_zero_cross", "ao_twin_peaks", "ao_bull"):
        assert bool(ao_cut[bkey][t]) == bool(ao_full[bkey][t]), f"Lookahead leak in {bkey}"

    # Causal 5-bar fractals identical at bar t=80
    f_cut = r_cut["frac"]
    f_full = r_full["frac"]
    for fkey in ("up_frac_at_t_minus_2", "dn_frac_at_t_minus_2", "bars_since_dn_frac", "fractal_bos_up"):
        assert int(f_cut[fkey][t]) == int(f_full[fkey][t]), f"Lookahead leak in {fkey}"
    assert np.isclose(f_cut["last_dn_frac_price"][t], f_full["last_dn_frac_price"][t], equal_nan=True)

    # Echo 5-check scorecard identical at bar t=80
    e_cut = r_cut["echo"]
    e_full = r_full["echo"]
    for ekey in ("c1_candle", "c2_vol", "c3_rsi_div", "c4_mom", "c5_ma", "ma_failed"):
        assert bool(e_cut[ekey][t]) == bool(e_full[ekey][t]), f"Lookahead leak in {ekey}"

    # Point-in-time sliced pivots identical when truncated causally at t=80
    piv_loc_cut = detect_local_atr_pivots(r_cut["h"], r_cut["lo"], r_cut["c"], r_cut["atr"], 2.0, 0.03)
    piv_loc_full_prefix = detect_local_atr_pivots(
        r_full["h"][:81], r_full["lo"][:81], r_full["c"][:81], r_full["atr"][:81], 2.0, 0.03
    )
    assert [(p.idx, p.kind, p.price) for p in piv_loc_cut] == [(p.idx, p.kind, p.price) for p in piv_loc_full_prefix]

    # Confirmed early Local-ATR pivots (idx <= 55) are invariant even to future bars up to 120
    piv_loc_120 = detect_local_atr_pivots(r_full["h"], r_full["lo"], r_full["c"], r_full["atr"], 2.0, 0.03)
    early_cut = [(p.idx, p.kind, round(p.price, 6)) for p in piv_loc_cut if p.idx <= 55]
    early_120 = [(p.idx, p.kind, round(p.price, 6)) for p in piv_loc_120 if p.idx <= 55]
    assert early_cut == early_120

    piv_bw_cut = detect_bw_fractal_pivots(r_cut["h"], r_cut["lo"], r_cut["atr"], 1.5)
    piv_bw_prefix = detect_bw_fractal_pivots(r_full["h"][:81], r_full["lo"][:81], r_full["atr"][:81], 1.5)
    assert [(p.idx, p.kind, p.price) for p in piv_bw_cut] == [(p.idx, p.kind, p.price) for p in piv_bw_prefix]

    piv_zz_cut = detect_zigzag_pivots_fast(r_cut["h"], r_cut["lo"], r_cut["c"], r_cut["atr"], "medium", "daily")
    piv_zz_prefix = detect_zigzag_pivots_fast(
        r_full["h"][:81], r_full["lo"][:81], r_full["c"][:81], r_full["atr"][:81], "medium", "daily"
    )
    assert [(p.idx, p.kind, p.price) for p in piv_zz_cut] == [(p.idx, p.kind, p.price) for p in piv_zz_prefix]

    # Causal HTF bisect_right mapping must never select an incomplete week
    w_df = resample_ohlcv(df_full, "weekly")
    w_dates = [ix.strftime("%Y-%m-%d") for ix in w_df.index]
    d_dates = [ix.strftime("%Y-%m-%d") for ix in df_full.index]
    for d_str in d_dates:
        w_pos = bisect.bisect_right(w_dates, d_str) - 1
        if w_pos >= 0:
            assert w_dates[w_pos] <= d_str, f"HTF week {w_dates[w_pos]} > daily date {d_str}"

