"""Isolated Challenger Benchmark Lab for PulseWave Package 1 (Round 2+).

Reads immutable 20-year per-ticker causal tapes (`backend/.cache/benchmark20y/_tapes/*.pkl`)
plus raw OHLCV JSONs to evaluate non-Echo Elliott Wave mechanisms and indicator rules without
touching production Package 1 code (`backend/packages/`).

Enforces strict anti-peeking:
  - Challengers run on Set A (32) + Locked Set B Dev Split (90).
  - ONLY Challengers that clear `check_dev_gate` are ever evaluated on the Locked Holdout
    Vault (89), and results are recorded verbatim to `backend/research/registry/`.
"""

from __future__ import annotations

import argparse
import bisect
import json
import math
import os
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.fetch_tiingo import _normalize_tiingo_rows
from backend.packages.pkg1_backtest import LONG_BADGES
from backend.research.ew_benchmark_lab import (
    BENCH20Y_DIR,
    HIST20Y_DIR,
    TAPES_DIR,
    _discover_work_items,
    _era_for_date,
    _summarize_trades,
)
from backend.research.registry import (
    CHAMPIONS_PATH,
    EXPERIMENTS_PATH,
    LOG_PATH,
    backfill_round1_history,
    check_dev_gate,
    check_holdout_gate,
    load_champions,
    load_experiments,
    load_universe_splits,
    record_experiment,
    render_experiment_log,
    save_champions,
)
from backend.resample import compute_atr, compute_ema, compute_sma, resample_ohlcv

SIDECARS_PATH = BENCH20Y_DIR / "_sidecars_v1.pkl"
CHAMPION_VERSION = "v1.2"
CHAMPION_TAG = "pkg1-champion-v1.2"
CHAMPION_COMMIT = "755e3e70929a5b79d933233ca10cec995df76322"
CHAMPION_PROMOTED_FROM = {
    "weekly": "R3_T5_09_Macro_SPY_GoldenCross",
    "daily": "R2_COMBO_T1_T4",
}

CHAMPION_SPECS: dict[str, dict[str, Any]] = {
    "weekly": {
        "mode": "pullback_plus_por",
        "ewo_struct": True,
        "buystop_wait": 0,
        "partial_15r_be": True,
        "partial_frac": 0.33,
        "partial_r": 1.5,
        "require_spy_50_gt_200d": True,
        "runner_trail": "atr30",
        "uncap_3r": True,
        "ignore_fib_target_on_runner": True,
    },
    "daily": {
        "mode": "pullback",
        "ewo_struct": False,
        "buystop_wait": 1,
        "partial_15r_be": True,
        "partial_frac": 0.33,
        "partial_r": 1.5,
        "runner_trail": "atr25",
        "uncap_3r": True,
        "ignore_fib_target_on_runner": False,
        "require_spy_above_200d": True,
    },
}

CHAMPION_NAMES = {
    "weekly": "Weekly v1.2 · SPY 50>200 DMA + EWO W4 + W3 POR + 33% @ +1.5R + 3.0× ATR Runner (NoCap)",
    "daily": "Daily v1.2 · SPY>=200D + 1-Bar Buy-Stop + 33% @ +1.5R + 2.5× ATR Runner",
}


def compute_wilder_adx(df: pd.DataFrame, period: int = 14) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute causal Wilder ADX(14), +DI(14), and -DI(14) with zero lookahead."""
    n = len(df)
    adx = np.full(n, np.nan, dtype=float)
    plus_di = np.full(n, np.nan, dtype=float)
    minus_di = np.full(n, np.nan, dtype=float)
    if n < period * 2 + 2:
        return adx, plus_di, minus_di

    highs = df["high"].to_numpy(dtype=float)
    lows = df["low"].to_numpy(dtype=float)
    closes = df["close"].to_numpy(dtype=float)

    tr = np.zeros(n, dtype=float)
    pdm = np.zeros(n, dtype=float)
    ndm = np.zeros(n, dtype=float)
    for i in range(1, n):
        up = highs[i] - highs[i - 1]
        dn = lows[i - 1] - lows[i]
        pdm[i] = up if (up > dn and up > 0.0) else 0.0
        ndm[i] = dn if (dn > up and dn > 0.0) else 0.0
        tr[i] = max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))

    s_tr = float(np.sum(tr[1 : period + 1]))
    s_pdm = float(np.sum(pdm[1 : period + 1]))
    s_ndm = float(np.sum(ndm[1 : period + 1]))
    dx = np.full(n, np.nan, dtype=float)

    for i in range(period, n):
        if i > period:
            s_tr = s_tr - (s_tr / period) + tr[i]
            s_pdm = s_pdm - (s_pdm / period) + pdm[i]
            s_ndm = s_ndm - (s_ndm / period) + ndm[i]
        if s_tr > 1e-12:
            pdi = 100.0 * (s_pdm / s_tr)
            ndi = 100.0 * (s_ndm / s_tr)
        else:
            pdi = 0.0
            ndi = 0.0
        plus_di[i] = pdi
        minus_di[i] = ndi
        denom = pdi + ndi
        dx[i] = 100.0 * abs(pdi - ndi) / denom if denom > 1e-12 else 0.0

    adx_seed_idx = 2 * period - 1
    if adx_seed_idx < n:
        seed_vals = dx[period : adx_seed_idx + 1]
        if not np.any(np.isnan(seed_vals)):
            cur_adx = float(np.mean(seed_vals))
            adx[adx_seed_idx] = cur_adx
            for i in range(adx_seed_idx + 1, n):
                if not np.isnan(dx[i]):
                    cur_adx = ((cur_adx * (period - 1)) + dx[i]) / period
                    adx[i] = cur_adx

    return adx, plus_di, minus_di


def compute_tf_sidecar(df: pd.DataFrame) -> dict[str, np.ndarray]:
    """Compute vectorized causal indicators aligned row-for-row with `df`."""
    n = len(df)
    dates = [idx.strftime("%Y-%m-%d") for idx in df.index]
    opens = df["open"].to_numpy(dtype=float)
    highs = df["high"].to_numpy(dtype=float)
    lows = df["low"].to_numpy(dtype=float)
    closes = df["close"].to_numpy(dtype=float)
    vols = df["volume"].to_numpy(dtype=float)

    atr14 = compute_atr(df, 14).to_numpy(dtype=float)
    ema20 = compute_ema(df["close"], 20).to_numpy(dtype=float)
    adx14, plus_di14, minus_di14 = compute_wilder_adx(df, 14)

    # 14-bar Choppiness Index
    prev_close = np.empty(n, dtype=float)
    prev_close[0] = closes[0]
    prev_close[1:] = closes[:-1]
    tr = np.maximum(
        highs - lows,
        np.maximum(np.abs(highs - prev_close), np.abs(lows - prev_close)),
    )
    sum_tr14 = pd.Series(tr, index=df.index).rolling(14, min_periods=14).sum().to_numpy(dtype=float)
    hh14 = df["high"].rolling(14, min_periods=14).max().to_numpy(dtype=float)
    ll14 = df["low"].rolling(14, min_periods=14).min().to_numpy(dtype=float)
    rng14 = hh14 - ll14
    chop14 = np.full(n, np.nan, dtype=float)
    valid_chop = (~np.isnan(sum_tr14)) & (~np.isnan(rng14)) & (rng14 > 1e-12) & (sum_tr14 > 0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        chop14[valid_chop] = 100.0 * np.log10(sum_tr14[valid_chop] / rng14[valid_chop]) / math.log10(14.0)

    # 20-bar Chaikin Money Flow
    hl = highs - lows
    with np.errstate(divide="ignore", invalid="ignore"):
        mf_mult = np.where(hl > 1e-12, ((closes - lows) - (highs - closes)) / hl, 0.0)
    mf_vol = mf_mult * vols
    mf_sum20 = pd.Series(mf_vol, index=df.index).rolling(20, min_periods=20).sum().to_numpy(dtype=float)
    vol_sum20 = pd.Series(vols, index=df.index).rolling(20, min_periods=20).sum().to_numpy(dtype=float)
    cmf20 = np.full(n, np.nan, dtype=float)
    valid_cmf = (~np.isnan(mf_sum20)) & (~np.isnan(vol_sum20)) & (vol_sum20 > 1e-9)
    cmf20[valid_cmf] = mf_sum20[valid_cmf] / vol_sum20[valid_cmf]

    # OBV > SMA(OBV, 20)
    obv = np.zeros(n, dtype=float)
    if n > 1:
        sign = np.sign(np.diff(closes))
        obv[1:] = np.cumsum(sign * vols[1:])
    obv_sma20 = pd.Series(obv, index=df.index).rolling(20, min_periods=20).mean().to_numpy(dtype=float)
    obv_gt_sma20 = np.where(np.isnan(obv_sma20), True, obv > obv_sma20)

    # Causal Wyckoff Spring
    wyckoff_spring = np.zeros(n, dtype=bool)
    for i in range(12, n):
        prior_low = float(np.min(lows[i - 12 : i - 2]))
        recent_min = float(np.min(lows[i - 2 : i + 1]))
        if recent_min < prior_low and closes[i] > prior_low and closes[i] > opens[i]:
            wyckoff_spring[i] = True

    return {
        "dates": dates,
        "atr14": atr14,
        "ema20": ema20,
        "adx14": adx14,
        "plus_di14": plus_di14,
        "minus_di14": minus_di14,
        "chop14": chop14,
        "cmf20": cmf20,
        "obv_gt_sma20": obv_gt_sma20.astype(bool),
        "wyckoff_spring": wyckoff_spring,
    }


def _build_sidecar_for_item(args: tuple[str, str]) -> tuple[str, dict[str, Any]]:
    sym, json_path_str = args
    rows = json.loads(Path(json_path_str).read_text(encoding="utf-8"))
    daily_df = _normalize_tiingo_rows(rows)
    weekly_df = resample_ohlcv(daily_df, "weekly")
    tape = pickle.loads((TAPES_DIR / f"{sym}.pkl").read_bytes())

    w_sc = compute_tf_sidecar(weekly_df)
    d_sc = compute_tf_sidecar(daily_df)
    if w_sc["dates"] != tape["weekly"]["dates"]:
        raise ValueError(f"Weekly date mismatch on {sym}: sidecar={len(w_sc['dates'])} tape={len(tape['weekly']['dates'])}")
    if d_sc["dates"] != tape["daily"]["dates"]:
        raise ValueError(f"Daily date mismatch on {sym}: sidecar={len(d_sc['dates'])} tape={len(tape['daily']['dates'])}")

    return sym, {
        "weekly": {k: v for k, v in w_sc.items() if k != "dates"},
        "daily": {k: v for k, v in d_sc.items() if k != "dates"},
        "w_len": len(w_sc["dates"]),
        "d_len": len(d_sc["dates"]),
    }


def _compute_spy_regime() -> dict[str, Any]:
    spy_path = HIST20Y_DIR / "SPY.json"
    if not spy_path.exists():
        raise FileNotFoundError(f"Missing SPY cache at {spy_path}")
    spy_rows = json.loads(spy_path.read_text(encoding="utf-8"))
    d_df = _normalize_tiingo_rows(spy_rows)
    w_df = resample_ohlcv(d_df, "weekly")

    d_cl = d_df["close"].to_numpy(dtype=float)
    d_s50 = compute_sma(d_df["close"], 50).to_numpy(dtype=float)
    d_s200 = compute_sma(d_df["close"], 200).to_numpy(dtype=float)

    w_cl = w_df["close"].to_numpy(dtype=float)
    w_s50 = compute_sma(w_df["close"], 50).to_numpy(dtype=float)
    w_s200 = compute_sma(w_df["close"], 200).to_numpy(dtype=float)

    d_above_200 = [bool(np.isnan(d_s200[i]) or d_cl[i] >= d_s200[i]) for i in range(len(d_df))]
    d_50_gt_200 = [bool(np.isnan(d_s50[i]) or np.isnan(d_s200[i]) or d_s50[i] > d_s200[i]) for i in range(len(d_df))]
    w_above_50 = [bool(np.isnan(w_s50[i]) or w_cl[i] >= w_s50[i]) for i in range(len(w_df))]
    w_above_200 = [bool(np.isnan(w_s200[i]) or w_cl[i] >= w_s200[i]) for i in range(len(w_df))]

    return {
        "d_dates": [idx.strftime("%Y-%m-%d") for idx in d_df.index],
        "d_above_200": d_above_200,
        "d_50_gt_200": d_50_gt_200,
        "w_dates": [idx.strftime("%Y-%m-%d") for idx in w_df.index],
        "w_above_50": w_above_50,
        "w_above_200": w_above_200,
    }


def _ensure_sidecars(items: list[tuple[str, str, str, Path]], force_rebuild: bool = False) -> dict[str, Any]:
    if SIDECARS_PATH.exists() and not force_rebuild:
        bundle = pickle.loads(SIDECARS_PATH.read_bytes())
        expected = {sym for sym, _, _, _ in items}
        if expected.issubset(bundle.get("tickers", {}).keys()) and "spy_regime" in bundle:
            return bundle

    t0 = time.time()
    print(f"Building causal indicator sidecars for {len(items)} tickers -> {SIDECARS_PATH}...")
    work = [(sym, str(jpath)) for sym, _, _, jpath in items]
    workers = min(len(work), os.cpu_count() or 2)
    tickers_sc: dict[str, Any] = {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(_build_sidecar_for_item, w) for w in work]
        for fut in as_completed(futs):
            sym, sc = fut.result()
            tickers_sc[sym] = sc

    bundle = {
        "version": "v1",
        "spy_regime": _compute_spy_regime(),
        "tickers": tickers_sc,
    }
    tmp = SIDECARS_PATH.with_suffix(".pkl.tmp")
    tmp.write_bytes(pickle.dumps(bundle, protocol=pickle.HIGHEST_PROTOCOL))
    tmp.replace(SIDECARS_PATH)
    print(f"Sidecars ready in {time.time() - t0:.1f}s.")
    return bundle


def _simulate_challenger_trade(
    opens: np.ndarray,
    highs: np.ndarray,
    lows: np.ndarray,
    closes: np.ndarray,
    dates: list[str],
    t: int,
    inv_price: float,
    tgt_price: float,
    long_horizon: int,
    *,
    atr14: np.ndarray | None = None,
    ema20: np.ndarray | None = None,
    buystop_wait: int = 0,
    trigger_price: float | None = None,
    partial_15r_be: bool = False,
    partial_frac: float = 0.33,
    partial_r: float = 1.5,
    atr_stop_buf_mult: float = 0.0,
    min_rr: float | None = None,
    runner_trail: str | None = None,
    uncap_3r: bool = False,
    ignore_fib_target_on_runner: bool = False,
) -> dict[str, Any] | None:
    """Zero-lookahead trade simulator supporting Track 1 & Track 4 challenger options."""
    n = len(closes)
    if t + 1 >= n:
        return None

    eff_inv = float(inv_price)
    if atr_stop_buf_mult > 0.0 and atr14 is not None and not np.isnan(atr14[t]):
        eff_inv = eff_inv - float(atr_stop_buf_mult) * float(atr14[t])

    if min_rr is not None:
        entry_est = float(closes[t]) if buystop_wait <= 0 else float(trigger_price if trigger_price is not None else highs[t])
        if not (entry_est > eff_inv * 1.005 and tgt_price > entry_est):
            return None
        est_rr = (float(tgt_price) - entry_est) / (entry_est - eff_inv)
        if est_rr < float(min_rr):
            return None

    if buystop_wait <= 0:
        entry_idx = t + 1
        entry_price = float(opens[entry_idx])
    else:
        trig = float(trigger_price if trigger_price is not None else highs[t])
        filled_idx: int | None = None
        filled_price = 0.0
        for w in range(1, buystop_wait + 1):
            j = t + w
            if j >= n:
                break
            o_j = float(opens[j])
            if o_j <= eff_inv:
                return None
            if float(highs[j]) > trig:
                filled_idx = j
                filled_price = max(o_j, trig)
                break
            if float(closes[j]) < eff_inv:
                return None
        if filled_idx is None:
            return None
        entry_idx = filled_idx
        entry_price = filled_price

    if not (entry_price > eff_inv * 1.02 and tgt_price > entry_price * 1.05):
        return None

    risk = entry_price - eff_inv
    effective_target = float(tgt_price) if uncap_3r else min(float(tgt_price), entry_price + 3.0 * risk)
    eff_horizon = (2 * long_horizon) if runner_trail is not None else long_horizon
    max_exit_idx = min(n - 1, entry_idx + eff_horizon)

    peak_high = entry_price  # MFE tracker
    trail_peak = entry_price  # Causal peak updated AFTER stop check on bar j
    trough_low = entry_price

    use_scale = partial_15r_be or (runner_trail is not None) or (partial_frac != 0.33 or partial_r != 1.5)
    if not use_scale:
        exit_idx = max_exit_idx
        exit_price = float(closes[max_exit_idx])
        outcome = "Horizon Exit"
        for j in range(entry_idx, max_exit_idx + 1):
            if highs[j] > peak_high:
                peak_high = float(highs[j])
            if lows[j] < trough_low:
                trough_low = float(lows[j])
            if closes[j] < eff_inv:
                exit_idx = j
                exit_price = float(closes[j])
                outcome = "Invalidated (Close)"
                break
            if highs[j] >= effective_target:
                exit_idx = j
                exit_price = float(effective_target)
                outcome = "Target Hit" if effective_target >= tgt_price * 0.99 else "Target Hit (+3R)"
                break
        ret_pct = (exit_price / entry_price - 1.0) * 100.0
        r_mult = (exit_price - entry_price) / max(risk, 1e-9)
    else:
        if runner_trail is not None and ignore_fib_target_on_runner:
            t1_price = entry_price + float(partial_r) * risk
        else:
            t1_price = min(effective_target, entry_price + float(partial_r) * risk)
        scaled = False
        rem = 1.0
        realized_ret = 0.0
        realized_r = 0.0
        exit_idx = max_exit_idx
        outcome = "Horizon Exit"

        atr_mult = 2.5 if runner_trail == "atr25" else (3.0 if runner_trail == "atr30" else 0.0)

        for j in range(entry_idx, max_exit_idx + 1):
            if highs[j] > peak_high:
                peak_high = float(highs[j])
            if lows[j] < trough_low:
                trough_low = float(lows[j])

            if scaled:
                if runner_trail in ("atr25", "atr30"):
                    prev_atr = float(atr14[j - 1]) if (atr14 is not None and j > 0 and not np.isnan(atr14[j - 1])) else math.nan
                    if not math.isnan(prev_atr):
                        trail_stop = max(entry_price, trail_peak - atr_mult * prev_atr)
                    else:
                        trail_stop = entry_price
                    stop_label = "Runner Trail Stop"
                elif runner_trail == "ema20":
                    ema_j = float(ema20[j]) if (ema20 is not None and not np.isnan(ema20[j])) else math.nan
                    trail_stop = max(entry_price, ema_j) if not math.isnan(ema_j) else entry_price
                    stop_label = "Runner Trail Stop"
                else:
                    trail_stop = entry_price
                    stop_label = "Breakeven Stop"

                if closes[j] < trail_stop:
                    c_j = float(closes[j])
                    realized_ret += rem * (c_j / entry_price - 1.0) * 100.0
                    realized_r += rem * ((c_j - entry_price) / max(risk, 1e-9))
                    exit_idx = j
                    outcome = stop_label
                    rem = 0.0
                    break
            else:
                if closes[j] < eff_inv:
                    c_j = float(closes[j])
                    realized_ret = (c_j / entry_price - 1.0) * 100.0
                    realized_r = (c_j - entry_price) / max(risk, 1e-9)
                    exit_idx = j
                    outcome = "Invalidated (Close)"
                    rem = 0.0
                    break

            if (not scaled) and highs[j] >= t1_price:
                if (
                    not (runner_trail is not None and ignore_fib_target_on_runner)
                    and highs[j] >= effective_target
                    and t1_price >= effective_target * 0.999
                ):
                    realized_ret = (effective_target / entry_price - 1.0) * 100.0
                    realized_r = (effective_target - entry_price) / max(risk, 1e-9)
                    exit_idx = j
                    outcome = "Target Hit"
                    rem = 0.0
                    break
                realized_ret += float(partial_frac) * (t1_price / entry_price - 1.0) * 100.0
                realized_r += float(partial_frac) * ((t1_price - entry_price) / max(risk, 1e-9))
                rem = 1.0 - float(partial_frac)
                scaled = True

            if not (runner_trail is not None and ignore_fib_target_on_runner) and highs[j] >= effective_target:
                realized_ret += rem * (effective_target / entry_price - 1.0) * 100.0
                realized_r += rem * ((effective_target - entry_price) / max(risk, 1e-9))
                exit_idx = j
                outcome = "Target Hit" if effective_target >= tgt_price * 0.99 else "Target Hit (+3R)"
                rem = 0.0
                break

            # Advance causal prior-bar peak AFTER stop/target checks on bar j
            if highs[j] > trail_peak:
                trail_peak = float(highs[j])

        if rem > 0.0:
            c_end = float(closes[max_exit_idx])
            realized_ret += rem * (c_end / entry_price - 1.0) * 100.0
            realized_r += rem * ((c_end - entry_price) / max(risk, 1e-9))
        ret_pct = realized_ret
        r_mult = realized_r

    mfe_pct = (peak_high / entry_price - 1.0) * 100.0
    mae_pct = (trough_low / entry_price - 1.0) * 100.0
    return {
        "entry_idx": entry_idx,
        "exit_idx": exit_idx,
        "entry_date": dates[entry_idx],
        "exit_date": dates[exit_idx],
        "entry_price": round(entry_price, 2),
        "inv_price": round(eff_inv, 2),
        "tgt_price": round(effective_target, 2),
        "return_pct": round(ret_pct, 2),
        "r_multiple": round(r_mult, 3),
        "mfe_pct": round(mfe_pct, 1),
        "mae_pct": round(mae_pct, 1),
        "outcome": outcome,
        "won": ret_pct > 0.0,
    }


def _evaluate_spec_on_tapes(
    tapes: dict[str, dict[str, Any]],
    sidecars: dict[str, Any],
    tf: str,
    spec: dict[str, Any],
    *,
    trade_log: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    is_weekly = tf == "weekly"
    long_horizon = 26 if is_weekly else 60
    cooldown = 2 if is_weekly else 6

    spy_reg = sidecars["spy_regime"]
    spy_d_dates = spy_reg["d_dates"]
    spy_w_dates = spy_reg["w_dates"]
    tickers_sc = sidecars["tickers"]

    trades: list[dict[str, Any]] = []
    for sym, tdata in sorted(tapes.items()):
        block = tdata.get(tf)
        if not block:
            continue
        sc = tickers_sc[sym][tf]
        opens = block["opens"]
        highs = block["highs"]
        lows = block["lows"]
        closes = block["closes"]
        dates = block["dates"]
        checkpoints = block["checkpoints"]

        atr14 = sc["atr14"]
        ema20 = sc["ema20"]
        adx14 = sc["adx14"]
        plus_di14 = sc["plus_di14"]
        minus_di14 = sc["minus_di14"]
        chop14 = sc["chop14"]
        cmf20 = sc["cmf20"]
        obv_gt_sma20 = sc["obv_gt_sma20"]
        wyckoff_spring = sc["wyckoff_spring"]

        next_allowed = 0
        for cp in checkpoints:
            t = cp["t"]
            if t < next_allowed:
                continue

            mode = spec.get("mode", "pullback")
            badge = cp["badge"]
            inv = cp["inv"]
            tgt = cp["tgt"]

            if mode == "pullback_plus_por":
                if cp["status"] == "bullish" and badge in LONG_BADGES:
                    pass
                elif cp["w3_por"]:
                    badge = "W3 Breakout"
                    inv = cp["por_inv"]
                    tgt = cp["por_target"]
                else:
                    continue
            else:
                if not (cp["status"] == "bullish" and badge in LONG_BADGES):
                    continue

            if inv is None or tgt is None:
                continue

            if (
                spec.get("ewo_struct")
                and badge == "W4 Support Hold"
                and not (cp["ewo_w3_peak_ok"] and cp["ewo_w4_reset_ok"])
            ):
                continue

            # Track 4 Regime / Chop / ADX / Volume Context filters
            d_str = cp["date"]
            sd_idx = bisect.bisect_right(spy_d_dates, d_str) - 1
            sw_idx = bisect.bisect_right(spy_w_dates, d_str) - 1
            spy_above_200d = bool(spy_reg["d_above_200"][sd_idx]) if sd_idx >= 0 else True
            spy_50_gt_200d = bool(spy_reg["d_50_gt_200"][sd_idx]) if sd_idx >= 0 else True
            spy_w_above_50 = bool(spy_reg["w_above_50"][sw_idx]) if sw_idx >= 0 else True

            if spec.get("require_spy_above_200d") and not spy_above_200d:
                continue
            if spec.get("require_spy_50_gt_200d") and not spy_50_gt_200d:
                continue
            if spec.get("require_spy_w_above_50") and not spy_w_above_50:
                continue

            if spec.get("max_chop14") is not None:
                ch_val = chop14[t]
                if not np.isnan(ch_val) and ch_val >= float(spec["max_chop14"]):
                    continue

            if spec.get("min_adx14") is not None:
                ax_val = adx14[t]
                if not np.isnan(ax_val):
                    if ax_val < float(spec["min_adx14"]):
                        continue
                    if spec.get("require_plus_di_ge_minus_di") and plus_di14[t] < minus_di14[t]:
                        continue

            if spec.get("min_cmf20") is not None:
                cmf_val = cmf20[t]
                if not np.isnan(cmf_val) and cmf_val <= float(spec["min_cmf20"]):
                    continue

            if spec.get("require_obv_gt_sma20") and not bool(obv_gt_sma20[t]):
                continue

            if spec.get("require_any_vol_accum"):
                cmf_val = cmf20[t]
                cmf_ok = True if np.isnan(cmf_val) else (cmf_val > 0.0)
                if not (cmf_ok or bool(obv_gt_sma20[t]) or bool(wyckoff_spring[t])):
                    continue

            eff_pfrac = float(spec.get("partial_frac", 0.33))
            eff_pr = float(spec.get("partial_r", 1.5))
            if spec.get("bear_tighten_exit") and not spy_above_200d:
                eff_pfrac = 0.50
                eff_pr = 1.0

            tr = _simulate_challenger_trade(
                opens=opens,
                highs=highs,
                lows=lows,
                closes=closes,
                dates=dates,
                t=t,
                inv_price=float(inv),
                tgt_price=float(tgt),
                long_horizon=long_horizon,
                atr14=atr14,
                ema20=ema20,
                buystop_wait=int(spec.get("buystop_wait", 0)),
                trigger_price=cp["sig_high"],
                partial_15r_be=bool(spec.get("partial_15r_be", True)),
                partial_frac=eff_pfrac,
                partial_r=eff_pr,
                atr_stop_buf_mult=float(spec.get("atr_stop_buf_mult", 0.0)),
                min_rr=spec.get("min_rr"),
                runner_trail=spec.get("runner_trail"),
                uncap_3r=bool(spec.get("uncap_3r", False)),
                ignore_fib_target_on_runner=bool(spec.get("ignore_fib_target_on_runner", False)),
            )
            if tr is None:
                continue

            tr["ticker"] = sym
            tr["group"] = tdata["group"]
            tr["signal_date"] = cp["date"]
            tr["badge"] = badge
            tr["era"] = _era_for_date(cp["date"])
            trades.append(tr)
            next_allowed = tr["exit_idx"] + cooldown

    if trade_log is not None:
        trade_log.extend(trades)

    is_trades = [tr for tr in trades if tr["signal_date"] <= "2016-12-31"]
    oos_trades = [tr for tr in trades if tr["signal_date"] >= "2017-01-01"]
    bear_trades = [
        tr for tr in trades if tr["era"] in ("2007-2009 (GFC Bear)", "2021-2022 (Rate-Hike Bear)")
    ]
    return {
        "all": _summarize_trades(trades),
        "is_2006_2016": _summarize_trades(is_trades),
        "oos_2017_2026": _summarize_trades(oos_trades),
        "bear_crash": _summarize_trades(bear_trades),
    }


def _load_tapes_split() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    items = _discover_work_items()
    splits = load_universe_splits()
    dev_set = set(splits["dev"])
    ho_set = set(splits["holdout"])

    set_a: dict[str, Any] = {}
    dev: dict[str, Any] = {}
    holdout: dict[str, Any] = {}
    set_b_all: dict[str, Any] = {}

    for sym, sname, gname, _ in items:
        obj = pickle.loads((TAPES_DIR / f"{sym}.pkl").read_bytes())
        obj["set_name"] = sname
        obj["group"] = gname
        if sname == "SetA":
            set_a[sym] = obj
        else:
            set_b_all[sym] = obj
            if sym in dev_set:
                dev[sym] = obj
            elif sym in ho_set:
                holdout[sym] = obj

    assert len(dev) == 90 and len(holdout) == 89, f"Unexpected split sizes: dev={len(dev)}, ho={len(holdout)}"
    return set_a, dev, holdout, set_b_all


def _wave1_challengers(base_spec: dict[str, Any]) -> list[tuple[str, str, str, dict[str, Any]]]:
    def _m(**overrides: Any) -> dict[str, Any]:
        d = dict(base_spec)
        d.update(overrides)
        return d

    return [
        # Track 1: Exit & Risk Architecture
        ("R2_T1_01_Trail_ATR25_NoCap", "Track 1 · Exit/Risk", "Scale @ 1.5R; 67% trails 2.5x ATR with Fib cap removed", _m(runner_trail="atr25", uncap_3r=True, ignore_fib_target_on_runner=True)),
        ("R2_T1_02_Trail_ATR30_NoCap", "Track 1 · Exit/Risk", "Scale @ 1.5R; 67% trails 3.0x ATR with Fib cap removed", _m(runner_trail="atr30", uncap_3r=True, ignore_fib_target_on_runner=True)),
        ("R2_T1_03_Trail_EMA20_NoCap", "Track 1 · Exit/Risk", "Scale @ 1.5R; 67% trails max(BE, 20 EMA) with Fib cap removed", _m(runner_trail="ema20", uncap_3r=True, ignore_fib_target_on_runner=True)),
        ("R2_T1_04_Trail_ATR25_KeepTgt", "Track 1 · Exit/Risk", "Scale @ 1.5R; 67% trails 2.5x ATR up to raw Fib target", _m(runner_trail="atr25", uncap_3r=True, ignore_fib_target_on_runner=False)),
        ("R2_T1_05_ATR_Buf_Stop_05", "Track 1 · Exit/Risk", "Widen close stop by 0.5x ATR(14) below wave invalidation", _m(atr_stop_buf_mult=0.5)),
        ("R2_T1_06_Min_RR_15", "Track 1 · Exit/Risk", "Require structural R:R >= 1.5 at signal bar", _m(min_rr=1.5)),
        ("R2_T1_07_Min_RR_20", "Track 1 · Exit/Risk", "Require structural R:R >= 2.0 at signal bar", _m(min_rr=2.0)),
        ("R2_T1_08_Scale50_15R_BE", "Track 1 · Exit/Risk", "Scale 50% at +1.5R and trail remaining 50% at close BE", _m(partial_frac=0.50, partial_r=1.5)),
        ("R2_T1_09_Scale33_20R_BE", "Track 1 · Exit/Risk", "Scale 33% at +2.0R and trail remaining 67% at close BE", _m(partial_frac=0.33, partial_r=2.0)),
        # Track 4: Market Regime, Chop/ADX & Volume Context
        ("R2_T4_01_SPY_Above_200D", "Track 4 · Regime/Vol", "Require SPY close >= 200 DMA", _m(require_spy_above_200d=True)),
        ("R2_T4_02_SPY_50_Gt_200D", "Track 4 · Regime/Vol", "Require SPY 50 DMA > 200 DMA (Golden Cross regime)", _m(require_spy_50_gt_200d=True)),
        ("R2_T4_03_SPY_Weekly_50W", "Track 4 · Regime/Vol", "Require SPY weekly close >= 50 WMA", _m(require_spy_w_above_50=True)),
        ("R2_T4_04_SPY_Bear_Tighten", "Track 4 · Regime/Vol", "When SPY < 200 DMA tighten scale to 50% @ +1.0R + close-BE", _m(bear_tighten_exit=True)),
        ("R2_T4_05_Chop_Lt_618", "Track 4 · Regime/Vol", "Skip entries in extreme chop (Choppiness Index >= 61.8)", _m(max_chop14=61.8)),
        ("R2_T4_06_ADX_Ge_18", "Track 4 · Regime/Vol", "Require Wilder ADX(14) >= 18", _m(min_adx14=18.0)),
        ("R2_T4_07_ADX18_PlusDI", "Track 4 · Regime/Vol", "Require ADX(14) >= 18 and +DI >= -DI", _m(min_adx14=18.0, require_plus_di_ge_minus_di=True)),
        ("R2_T4_08_CMF20_Positive", "Track 4 · Regime/Vol", "Require 20-bar Chaikin Money Flow > 0", _m(min_cmf20=0.0)),
        ("R2_T4_09_OBV_Above_SMA20", "Track 4 · Regime/Vol", "Require OBV > SMA(OBV, 20)", _m(require_obv_gt_sma20=True)),
        ("R2_T4_10_Vol_Accum_Any", "Track 4 · Regime/Vol", "Require CMF(20) > 0 OR OBV > SMA(20) OR Wyckoff Spring", _m(require_any_vol_accum=True)),
    ]


def _fmt_line(label: str, st: dict[str, Any]) -> str:
    if not st or not st.get("n"):
        return f"{label}: n=0"
    csh = f"{st['cohort_sharpe']:+.2f}" if st.get("cohort_sharpe") is not None else "n/a"
    return f"{label}: n={st['n']:4d} Win={st['win_rate']:5.1f}% Ret={st['avg_ret']:+6.2f}% R={st['avg_r']:+5.3f} PF={st['pf']:4.2f} Inv={st['inv_pct']:4.1f}% cSh={csh}"


WARNING_SOURCE = "R3_WARN_05_Strict_W5_EMA9_WB_EMA21"


def _promote_champion() -> None:
    """Promote only previously verified results. Never reopen the holdout for a release."""
    rows = {(e["exp_id"], e["timeframe"]): e for e in load_experiments()}
    previous = load_champions()
    champions = {}
    updates = []
    for tf, source in CHAMPION_PROMOTED_FROM.items():
        old = rows["R2_CHAMPION_V1_1", tf]
        long = rows[source, tf]
        warning = rows[WARNING_SOURCE, tf]
        for row in (long, warning):
            if not (row.get("dev_passed") and row.get("evaluated_holdout") and row.get("holdout")
                    and row["verdict"] in {"CANDIDATE_PASS", "PROMOTED_TO_V1_1", "PROMOTED_TO_V1_2"}):
                raise ValueError(f"Unverified promotion source {row['exp_id']} ({tf})")
        if long["params"] != CHAMPION_SPECS[tf] or warning["params"] != {"w5_ema9": True, "wb_ema21_or_spy200": True}:
            raise ValueError(f"Unexpected promotion parameters for {tf}")
        metrics = {k: long[k] for k in (
            "dev", "dev_is", "dev_oos", "dev_bear", "set_a", "holdout", "holdout_is", "holdout_oos", "holdout_bear"
        )}
        provenance = {
            "git_tag": CHAMPION_TAG, "commit": CHAMPION_COMMIT, "promoted_from": source,
            "warning_source": WARNING_SOURCE, "warning_spec": warning["params"],
        }
        prior = previous.get(tf, {})
        same_run = prior.get("spec") == long["params"] and all(prior.get(k) == v for k, v in metrics.items())
        champions[tf] = {
            "version": CHAMPION_VERSION, **provenance,
            "previous_version": "v1.1", "previous_git_tag": "pkg1-champion-v1.1",
            "strategy_name": CHAMPION_NAMES[tf], "spec": CHAMPION_SPECS[tf], **metrics,
            # The source ledger has split results only, not a pooled 179-ticker run.
            "set_b_all": prior.get("set_b_all") if same_run else None,
        }
        updates.append({**old, "verdict": "SUPERSEDED_CHAMPION", "holdout_reasons": [f"Superseded by {CHAMPION_TAG}"]})
        if tf == "weekly":
            updates.append({**long, "verdict": "PROMOTED_TO_V1_2"})
        updates.append({**warning, "verdict": "PROMOTED_TO_V1_2"})
        key = ("R3_CHAMPION_V1_2", tf)
        active = {
            "exp_id": key[0], "round": 3, "track": "Champion v1.2", "timeframe": tf,
            "parent_champion": "v1.1", **provenance, "hypothesis": CHAMPION_NAMES[tf],
            "params": CHAMPION_SPECS[tf], "evaluated_holdout": True, "verdict": "ACTIVE_CHAMPION",
            **metrics, "holdout_reasons": [f"Verified long results from {source}. Warnings from {WARNING_SOURCE}."],
        }
        if key in rows:
            active["recorded_at"] = rows[key]["recorded_at"]
        updates.append(active)

    for update in updates:
        record_experiment(update, overwrite=True)
    save_champions(champions)
    render_experiment_log(CHAMPIONS_PATH, EXPERIMENTS_PATH, LOG_PATH)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run isolated Challenger experiments with Dev/Holdout governance.")
    parser.add_argument("--init-registry", action="store_true", help="Initialize champions.json and backfill Round 1 history.")
    parser.add_argument("--run-wave1", action="store_true", help="Run Round 2 Wave 1 (Track 1 + Track 4) Challengers.")
    parser.add_argument("--promote-champion", action="store_true", help="Promote current CHAMPION_SPECS to active Champions in registry.")
    parser.add_argument("--rebuild-sidecars", action="store_true", help="Force rebuild causal indicator sidecar cache.")
    args = parser.parse_args()
    if args.promote_champion:
        if args.init_registry or args.run_wave1 or args.rebuild_sidecars:
            parser.error("Run --promote-champion separately from research or initialization.")
        _promote_champion()
        print(f"Promoted {CHAMPION_TAG} from verified registry rows without reopening the holdout.")
        return

    t0 = time.time()
    items = _discover_work_items()
    sidecars = _ensure_sidecars(items, force_rebuild=args.rebuild_sidecars)
    set_a, dev_tapes, ho_tapes, set_b_all = _load_tapes_split()
    print(f"Loaded SetA={len(set_a)}, Dev={len(dev_tapes)}, Holdout={len(ho_tapes)}, SetB={len(set_b_all)}")

    champions_payload: dict[str, Any] = {}
    champ_bundles: dict[str, dict[str, Any]] = {}

    for tf in ("weekly", "daily"):
        spec = CHAMPION_SPECS[tf]
        res_a = _evaluate_spec_on_tapes(set_a, sidecars, tf, spec)
        res_dev = _evaluate_spec_on_tapes(dev_tapes, sidecars, tf, spec)
        res_ho = _evaluate_spec_on_tapes(ho_tapes, sidecars, tf, spec)
        res_all = _evaluate_spec_on_tapes(set_b_all, sidecars, tf, spec)

        champ_bundles[tf] = {"set_a": res_a, "dev": res_dev, "holdout": res_ho, "set_b_all": res_all}
        champions_payload[tf] = {
            "version": CHAMPION_VERSION,
            "git_tag": CHAMPION_TAG,
            "commit": CHAMPION_COMMIT,
            "previous_version": "v1.1",
            "previous_git_tag": "pkg1-champion-v1.1",
            "promoted_from": CHAMPION_PROMOTED_FROM[tf],
            "strategy_name": CHAMPION_NAMES[tf],
            "spec": spec,
            "set_a": res_a["all"],
            "dev": res_dev["all"],
            "dev_is": res_dev["is_2006_2016"],
            "dev_oos": res_dev["oos_2017_2026"],
            "dev_bear": res_dev["bear_crash"],
            "holdout": res_ho["all"],
            "holdout_is": res_ho["is_2006_2016"],
            "holdout_oos": res_ho["oos_2017_2026"],
            "holdout_bear": res_ho["bear_crash"],
            "set_b_all": res_all["all"],
        }
        print(f"\n[{tf.upper()} {CHAMPION_VERSION} CHAMPION]")
        print(" ", _fmt_line("SetB(179)", res_all["all"]))
        print(" ", _fmt_line("Dev(90)  ", res_dev["all"]), f"| Bear PF={res_dev['bear_crash']['pf']}")
        print(" ", _fmt_line("Hold(89) ", res_ho["all"]), f"| Bear PF={res_ho['bear_crash']['pf']}")

    if args.init_registry or not CHAMPIONS_PATH.exists():
        save_champions(champions_payload)
        n_r1 = backfill_round1_history(overwrite=True)
        print(f"\nSaved {CHAMPIONS_PATH} and backfilled {n_r1} Round 1 entries -> {EXPERIMENTS_PATH}")

    if args.run_wave1:
        for tf in ("weekly", "daily"):
            cb_dev = champ_bundles[tf]["dev"]
            cb_ho = champ_bundles[tf]["holdout"]

            print(f"\n{'=' * 110}\nWAVE 1 CHALLENGERS — {tf.upper()} (DEV 90 SPLIT FIRST; LOCKED HOLDOUT 89 ONLY FOR DEV PASSERS)\n{'=' * 110}")

            challengers = _wave1_challengers(CHAMPION_SPECS[tf])
            t1_passers: list[tuple[str, float, float, dict[str, Any]]] = []
            t4_passers: list[tuple[str, float, float, dict[str, Any]]] = []

            def _eval_and_log(exp_id: str, track: str, hyp: str, spec: dict[str, Any]) -> bool:
                res_a = _evaluate_spec_on_tapes(set_a, sidecars, tf, spec)
                res_dev = _evaluate_spec_on_tapes(dev_tapes, sidecars, tf, spec)
                dev_ok, dev_reasons = check_dev_gate(
                    cb_dev["all"],
                    res_dev["all"],
                    res_dev["is_2006_2016"],
                    res_dev["oos_2017_2026"],
                    cb_dev["bear_crash"],
                    res_dev["bear_crash"],
                )

                ho_res: dict[str, Any] | None = None
                ho_ok = False
                ho_reasons: list[str] = []
                if dev_ok:
                    ho_res = _evaluate_spec_on_tapes(ho_tapes, sidecars, tf, spec)
                    ho_ok, ho_reasons = check_holdout_gate(
                        cb_ho["all"],
                        ho_res["all"],
                        ho_res["is_2006_2016"],
                        ho_res["oos_2017_2026"],
                        cb_ho["bear_crash"],
                        ho_res["bear_crash"],
                    )
                    verdict = "CANDIDATE_PASS" if ho_ok else "REJECTED_ON_HOLDOUT"
                else:
                    verdict = "REJECTED_ON_DEV"

                record_experiment({
                    "exp_id": exp_id,
                    "round": 2,
                    "track": track,
                    "timeframe": tf,
                    "parent_champion": "v1.0",
                    "hypothesis": hyp,
                    "params": spec,
                    "evaluated_holdout": bool(dev_ok),
                    "verdict": verdict,
                    "dev_passed": dev_ok,
                    "dev_reasons": dev_reasons,
                    "dev": res_dev["all"],
                    "dev_is": res_dev["is_2006_2016"],
                    "dev_oos": res_dev["oos_2017_2026"],
                    "dev_bear": res_dev["bear_crash"],
                    "set_a": res_a["all"],
                    "holdout": ho_res["all"] if ho_res else None,
                    "holdout_is": ho_res["is_2006_2016"] if ho_res else None,
                    "holdout_oos": ho_res["oos_2017_2026"] if ho_res else None,
                    "holdout_bear": ho_res["bear_crash"] if ho_res else None,
                    "holdout_reasons": ho_reasons if dev_ok else None,
                }, overwrite=True)

                pf_v = float(res_dev["all"].get("pf") or 0.0)
                csh_v = float(res_dev["all"].get("cohort_sharpe") or 0.0)
                if dev_ok and exp_id.startswith("R2_T1_"):
                    t1_passers.append((exp_id, pf_v, csh_v, spec))
                elif dev_ok and exp_id.startswith("R2_T4_"):
                    t4_passers.append((exp_id, pf_v, csh_v, spec))

                print(f"  {exp_id:29s} | {_fmt_line('Dev', res_dev['all'])} | Bear={res_dev['bear_crash']['pf']} | {verdict}")
                if dev_ok and ho_res:
                    print(f"    -> HOLDOUT PASSAGE VERDICT  | {_fmt_line('HO ', ho_res['all'])} | Bear={ho_res['bear_crash']['pf']} | {'; '.join(ho_reasons)}")
                return dev_ok

            for exp_id, track, hyp, spec in challengers:
                _eval_and_log(exp_id, track, hyp, spec)

            if t1_passers and t4_passers:
                t1_passers.sort(key=lambda x: (-x[1], -x[2]))
                t4_passers.sort(key=lambda x: (-x[1], -x[2]))
                best_t1 = t1_passers[0]
                best_t4 = t4_passers[0]
                combo_spec = dict(best_t1[3])
                for k, v in best_t4[3].items():
                    if k not in CHAMPION_SPECS[tf] or v != CHAMPION_SPECS[tf][k]:
                        combo_spec[k] = v
                _eval_and_log(
                    "R2_COMBO_T1_T4",
                    "Track 1 + Track 4 Combo",
                    f"Best Dev Track 1 ({best_t1[0]}) + Best Dev Track 4 ({best_t4[0]})",
                    combo_spec,
                )

    render_experiment_log(CHAMPIONS_PATH, EXPERIMENTS_PATH, LOG_PATH)
    print(f"\nGenerated {LOG_PATH} (total time {time.time() - t0:.1f}s).")


if __name__ == "__main__":
    main()
