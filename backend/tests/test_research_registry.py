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
from backend.research.wave3_lab import (
    _simulate_trade_wave3,
    compute_anchored_vwap_at,
    compute_causal_monthly_trend,
    compute_wave3_indicators,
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
    assert champs["weekly"]["version"] == "v1.2"
    assert champs["daily"]["version"] == "v1.2"
    assert champs["weekly"]["git_tag"] == "pkg1-champion-v1.2"
    assert champs["daily"]["git_tag"] == "pkg1-champion-v1.2"

    exps = load_experiments()
    keys = [(e["exp_id"], e["timeframe"]) for e in exps]
    assert len(keys) == len(set(keys)), "Duplicate (exp_id, timeframe) found in experiments.jsonl"

    # Verify v1.2 Champion + Wave 2 + Wave 3 experiments are recorded cleanly for both timeframes
    for tf in ("weekly", "daily"):
        rows = {r["exp_id"]: r for r in exps if r["timeframe"] == tf}
        assert rows["R2_CHAMPION_V1_1"]["verdict"] == "SUPERSEDED_CHAMPION"
        assert [k for k, r in rows.items() if r["verdict"] == "ACTIVE_CHAMPION"] == ["R3_CHAMPION_V1_2"]
        source = "R3_T5_09_Macro_SPY_GoldenCross" if tf == "weekly" else "R2_COMBO_T1_T4"
        assert champs[tf]["spec"] == rows[source]["params"]
        assert champs[tf]["holdout"] == rows[source]["holdout"] == rows["R3_CHAMPION_V1_2"]["holdout"]
        assert rows["R3_WARN_05_Strict_W5_EMA9_WB_EMA21"]["verdict"] == "PROMOTED_TO_V1_2"
        assert ("R2_T2_01_NEoWave_W3_Velocity", tf) in keys
        assert ("R2_T2_06_Pivot_LocalATR_30", tf) in keys
        assert ("R2_T3_01_Miner_DTosc_Cross", tf) in keys
        assert ("R2_T3_06_Ablate_NoCandle", tf) in keys
        assert ("R2_T3_14_Score_7Check_Ge3", tf) in keys
        assert ("R3_T5_01_VCP_Vol_Contraction", tf) in keys
        assert ("R3_T5_04_AVWAP_Wave0_Hold", tf) in keys
        assert ("R3_T5_09_Macro_SPY_GoldenCross", tf) in keys
        assert ("R3_T6_01_W2Sweet_Score_Ge3", tf) in keys
        assert ("R3_T6_07_TwoStage_Ratchet_Trail", tf) in keys
        assert ("R3_WARN_00_Baseline_V1_1", tf) in keys

    for row in exps:
        if not row.get("evaluated_holdout", False):
            assert row.get("holdout") is None, f"Anti-peeking violation on {row['exp_id']} ({row['timeframe']})"

    log_txt = LOG_PATH.read_text(encoding="utf-8")
    assert "pkg1-champion-v1.2" in log_txt
    assert log_txt.count("| `R3_CHAMPION_V1_2` |") == 2
    assert "Round 3 Challengers" in log_txt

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


def test_wave3_indicators_causal_invariance() -> None:
    df_full = _make_synthetic_ohlcv(120)
    df_cut = df_full.iloc[:81]
    t_cut = 80

    w3_keys = (
        "bb_width_20",
        "bb_width_pct100",
        "bb_mid_20",
        "kc_ratio",
        "bars_since_squeeze",
        "atr_pct",
        "atr_pct_sma50",
        "rsi14",
        "rsi14_min_win",
        "ema9",
        "ema21",
        "high_52w",
        "range_pos_3y",
    )

    for tf in ("daily", "weekly"):
        ind_cut = compute_wave3_indicators(df_cut, tf)
        ind_full = compute_wave3_indicators(df_full, tf)
        for key in w3_keys:
            v_cut = ind_cut[key][t_cut]
            v_full = ind_full[key][t_cut]
            assert np.isclose(v_cut, v_full, equal_nan=True), f"Wave3 lookahead leak in {tf}.{key}"

    # Verify longer series where 100-bar percentile, 52w high, and 3y range position are all non-NaN
    df_long = _make_synthetic_ohlcv(320)
    df_long_cut = df_long.iloc[:281]
    t_long = 280
    ind_l_cut = compute_wave3_indicators(df_long_cut, "daily")
    ind_l_full = compute_wave3_indicators(df_long, "daily")
    for key in w3_keys:
        assert not np.isnan(ind_l_cut[key][t_long]), f"Expected non-NaN for {key} at t={t_long}"
        assert np.isclose(ind_l_cut[key][t_long], ind_l_full[key][t_long], equal_nan=False), (
            f"Long-window lookahead leak in {key}"
        )

    # Anchored VWAP invariance at bar t=80
    avwap_cut = compute_anchored_vwap_at(
        df_cut["high"].to_numpy(dtype=float),
        df_cut["low"].to_numpy(dtype=float),
        df_cut["close"].to_numpy(dtype=float),
        df_cut["volume"].to_numpy(dtype=float),
        start_idx=20,
        end_idx=80,
    )
    avwap_full = compute_anchored_vwap_at(
        df_full["high"].to_numpy(dtype=float),
        df_full["low"].to_numpy(dtype=float),
        df_full["close"].to_numpy(dtype=float),
        df_full["volume"].to_numpy(dtype=float),
        start_idx=20,
        end_idx=80,
    )
    assert np.isclose(avwap_cut, avwap_full)

    # Causal monthly trend mapping never peeks into incomplete months
    m_cut = resample_ohlcv(df_long_cut, "monthly")
    m_full = resample_ohlcv(df_long, "monthly")
    m_dates_full = [ix.strftime("%Y-%m-%d") for ix in m_full.index]
    d_dates_cut = [ix.strftime("%Y-%m-%d") for ix in df_long_cut.index]
    for sma_p in (6, 10):
        mt_cut = compute_causal_monthly_trend(m_cut, d_dates_cut, sma_period=sma_p)
        mt_full = compute_causal_monthly_trend(m_full, d_dates_cut, sma_period=sma_p)
        assert bool(mt_cut[t_long]) == bool(mt_full[t_long]), f"Monthly leak for sma_period={sma_p}"
    for d_str in d_dates_cut:
        pos = bisect.bisect_right(m_dates_full, d_str) - 1
        if pos >= 0:
            assert m_dates_full[pos] <= d_str


def test_wave3_trade_simulator_causal_rules() -> None:
    n = 35
    dates = [f"2026-01-{i + 1:02d}" if i < 31 else f"2026-02-{i - 30:02d}" for i in range(n)]

    # 1. early_be_r=1.0 must NOT arm breakeven stop on the same bar j that intrabar hits +1.0R
    opens = np.full(n, 100.0)
    highs = np.full(n, 101.0)
    lows = np.full(n, 99.0)
    closes = np.full(n, 100.0)
    atr14 = np.full(n, 4.0)
    highs[5] = 112.0   # >= +1.0R (110), arms BE ONLY starting bar 6
    closes[5] = 96.0   # >= inv (90), < entry (100) -> MUST hold bar 5
    closes[6] = 98.0   # < entry (100) -> MUST exit Early BE Stop on bar 6
    tr_be = _simulate_trade_wave3(
        opens, highs, lows, closes, dates,
        t=2, inv_price=90.0, tgt_price=130.0, long_horizon=20,
        atr14=atr14, partial_15r_be=True, uncap_3r=True, early_be_r=1.0,
    )
    assert tr_be is not None
    assert tr_be["outcome"] == "Early BE Stop"
    assert tr_be["exit_idx"] == 6, f"Expected bar 6 exit (causal BE latch), got {tr_be['exit_idx']}"

    # 2. ratchet_r=3.0 must NOT tighten ATR multiplier on the same bar j that spikes to +3.0R
    o2 = np.full(n, 100.0)
    h2 = np.full(n, 101.0)
    l2 = np.full(n, 99.0)
    c2 = np.full(n, 100.0)
    h2[5] = 116.0  # Scales at +1.5R (115), prior peak becomes 116
    c2[5] = 114.0
    h2[6] = 132.0  # Intrabar >= +3.0R (130), prior peak is still 116 -> uses 3.0x ATR (104 < 121) -> holds bar 6
    c2[6] = 121.0
    h2[7] = 126.0  # Now prior peak=132 >= 130 -> ratchets to 1.5x ATR -> stop=132-6=126 -> close 125 exits bar 7
    c2[7] = 125.0
    tr_ratchet = _simulate_trade_wave3(
        o2, h2, l2, c2, dates,
        t=2, inv_price=90.0, tgt_price=125.0, long_horizon=20,
        atr14=atr14, partial_15r_be=True, runner_trail="atr30", uncap_3r=True,
        ignore_fib_target_on_runner=True, ratchet_r=3.0, ratchet_atr_mult=1.5,
    )
    assert tr_ratchet is not None
    assert tr_ratchet["outcome"] == "Runner Trail Stop"
    assert tr_ratchet["exit_idx"] == 7, f"Expected bar 7 exit (causal ratchet), got {tr_ratchet['exit_idx']}"

    # 3. stale_bars=5 exits stagnant unscaled trades below +0.25R
    o3 = np.full(n, 100.0)
    h3 = np.full(n, 101.0)
    l3 = np.full(n, 99.0)
    c3 = np.full(n, 100.0)
    c3[8] = 101.0  # entry_idx=3 -> 5 bars later is j=8; close 101 < +0.25R (102.5)
    tr_stale = _simulate_trade_wave3(
        o3, h3, l3, c3, dates,
        t=2, inv_price=90.0, tgt_price=130.0, long_horizon=20,
        atr14=atr14, partial_15r_be=True, runner_trail="atr25", uncap_3r=True,
        stale_bars=5, stale_min_r=0.25,
    )
    assert tr_stale is not None
    assert tr_stale["outcome"] == "Stale Time Stop"
    assert tr_stale["exit_idx"] == 8

    # 4. unscaled_horizon=10 exits unscaled trade at bar 13, whereas scaled trade continues to bar 28
    o4 = np.full(n, 100.0)
    h4 = np.full(n, 101.0)
    l4 = np.full(n, 99.0)
    c4 = np.full(n, 100.0)
    tr_unscaled = _simulate_trade_wave3(
        o4, h4, l4, c4, dates,
        t=2, inv_price=90.0, tgt_price=130.0, long_horizon=10,
        atr14=atr14, partial_15r_be=True, runner_trail="atr30", uncap_3r=True,
        ignore_fib_target_on_runner=True, unscaled_horizon=10, runner_horizon=25,
    )
    assert tr_unscaled is not None
    assert tr_unscaled["outcome"] == "Horizon Exit"
    assert tr_unscaled["exit_idx"] == 13

    h4_sc = np.full(n, 101.0)
    c4_sc = np.full(n, 118.0)  # Above entry BE stop
    c4_sc[:8] = 100.0
    h4_sc[8] = 116.0  # Scales at bar 8 before unscaled horizon 13
    c4_sc[8] = 114.0
    tr_scaled = _simulate_trade_wave3(
        o4, h4_sc, l4, c4_sc, dates,
        t=2, inv_price=90.0, tgt_price=130.0, long_horizon=10,
        atr14=atr14, partial_15r_be=True, runner_trail="atr30", uncap_3r=True,
        ignore_fib_target_on_runner=True, unscaled_horizon=10, runner_horizon=25,
    )
    assert tr_scaled is not None
    assert tr_scaled["exit_idx"] == 28  # entry_idx (3) + runner_horizon (25)

    # 5. w5_climax_exit triggers on RSI(14) >= 78 rollover below 9 EMA while scaled runner is active
    o5 = np.full(n, 100.0)
    h5 = np.full(n, 101.0)
    l5 = np.full(n, 99.0)
    c5 = np.full(n, 118.0)
    rsi_climax = np.full(n, 60.0)
    ema9_climax = np.full(n, 110.0)
    h5[5] = 116.0
    c5[5] = 114.0
    h5[6] = 124.0
    c5[6] = 122.0
    rsi_climax[6] = 80.0
    ema9_climax[6] = 119.0
    h5[7] = 121.0
    c5[7] = 119.0  # Chandelier stop is 124 - 12 = 112 < 119, but below ema9=121 + RSI drop 80 -> 76 triggers Climax exit
    rsi_climax[7] = 76.0
    ema9_climax[7] = 121.0
    tr_climax = _simulate_trade_wave3(
        o5, h5, l5, c5, dates,
        t=2, inv_price=90.0, tgt_price=125.0, long_horizon=20,
        atr14=atr14, rsi14=rsi_climax, ema9=ema9_climax,
        partial_15r_be=True, runner_trail="atr30", uncap_3r=True,
        ignore_fib_target_on_runner=True, w5_climax_exit=True,
    )
    assert tr_climax is not None
    assert tr_climax["outcome"] == "Climax Rollover Exit"
    assert tr_climax["exit_idx"] == 7


