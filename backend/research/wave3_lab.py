"""Wave 3 Challenger Research Lab for PulseWave Package 1 (Round 3, Tracks 5 & 6).

Evaluates non-Echo Elliott Wave confluence, macro/HTF alignment, setup-specific execution,
adaptive runner exits, and Bearish Warnings v2 strictly against the active v1.1 Champions
(`pkg1-champion-v1.1`) on Set A (32) + Locked Dev Split (90), touching the Locked Holdout
Vault (89) ONLY when a Challenger clears `check_dev_gate` (or the Track 6B Warnings Dev Gate).

Never touches production `backend/packages/`.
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
from backend.research.challenger_lab import (
    CHAMPION_SPECS,
    _ensure_sidecars,
    _fmt_line,
    _load_tapes_split,
)
from backend.research.ew_benchmark_lab import (
    BENCH20Y_DIR,
    TAPES_DIR,
    _discover_work_items,
    _era_for_date,
    _extract_wave_structure,
    _summarize_trades,
)
from backend.research.registry import (
    CHAMPIONS_PATH,
    EXPERIMENTS_PATH,
    LOG_PATH,
    check_dev_gate,
    check_holdout_gate,
    load_champions,
    record_experiment,
    render_experiment_log,
)
from backend.research.wave2_lab import _ensure_wave2_sidecars, detect_zigzag_pivots_fast
from backend.resample import compute_atr, compute_ema, compute_rsi, compute_sma, resample_ohlcv

WAVE3_SIDECARS_PATH = BENCH20Y_DIR / "_sidecars_wave3_v1.pkl"


# ---------------------------------------------------------------------------
# Causal Indicators (Zero Future Lookahead)
# ---------------------------------------------------------------------------

def compute_wave3_indicators(df: pd.DataFrame, tf: str) -> dict[str, np.ndarray]:
    """Compute strictly causal Wave 3 indicator arrays aligned row-for-row with `df`."""
    highs = df["high"].to_numpy(dtype=float)
    lows = df["low"].to_numpy(dtype=float)
    closes = df["close"].to_numpy(dtype=float)
    n = len(closes)

    atr14 = compute_atr(df, 14).to_numpy(dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        atr_pct = np.where(closes > 1e-9, atr14 / closes, np.nan)
    atr_pct_sma50 = pd.Series(atr_pct, index=df.index).rolling(50, min_periods=20).mean().to_numpy(dtype=float)

    bb_mid_20 = compute_sma(df["close"], 20).to_numpy(dtype=float)
    bb_std_20 = df["close"].rolling(20, min_periods=20).std(ddof=0).to_numpy(dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        bb_width_20 = np.where((~np.isnan(bb_mid_20)) & (bb_mid_20 > 1e-9), (4.0 * bb_std_20) / bb_mid_20, np.nan)

    bb_width_pct100 = np.full(n, np.nan, dtype=float)
    for i in range(n):
        cur_w = bb_width_20[i]
        if math.isnan(cur_w):
            continue
        win = bb_width_20[max(0, i - 99) : i + 1]
        valid = win[~np.isnan(win)]
        if len(valid) >= 30:
            bb_width_pct100[i] = float(np.mean(valid <= cur_w))

    with np.errstate(divide="ignore", invalid="ignore"):
        kc_ratio = np.where(
            (~np.isnan(bb_std_20)) & (~np.isnan(atr14)) & (atr14 > 1e-12),
            (4.0 * bb_std_20) / (3.0 * atr14),
            np.nan,
        )

    bars_since_squeeze = np.full(n, 999999, dtype=np.int32)
    for i in range(n):
        kv = kc_ratio[i]
        if not math.isnan(kv) and kv <= 1.0:
            bars_since_squeeze[i] = 0
        elif i > 0 and bars_since_squeeze[i - 1] < 999999:
            bars_since_squeeze[i] = int(bars_since_squeeze[i - 1]) + 1

    rsi14 = compute_rsi(df["close"], 14).to_numpy(dtype=float)
    rsi_win = 8 if tf == "weekly" else 15
    rsi14_min_win = pd.Series(rsi14, index=df.index).rolling(rsi_win, min_periods=1).min().to_numpy(dtype=float)

    ema9 = compute_ema(df["close"], 9).to_numpy(dtype=float)
    ema21 = compute_ema(df["close"], 21).to_numpy(dtype=float)

    w52_win = 52 if tf == "weekly" else 252
    high_52w = df["high"].rolling(w52_win, min_periods=20).max().to_numpy(dtype=float)

    y3_win = 156 if tf == "weekly" else 756
    hi_3y = df["high"].rolling(y3_win, min_periods=40).max().to_numpy(dtype=float)
    lo_3y = df["low"].rolling(y3_win, min_periods=40).min().to_numpy(dtype=float)
    span_3y = hi_3y - lo_3y
    with np.errstate(divide="ignore", invalid="ignore"):
        range_pos_3y = np.where((~np.isnan(span_3y)) & (span_3y > 1e-9), (closes - lo_3y) / span_3y, np.nan)

    _ = lows
    return {
        "atr14": atr14,
        "atr_pct": atr_pct,
        "atr_pct_sma50": atr_pct_sma50,
        "bb_mid_20": bb_mid_20,
        "bb_std_20": bb_std_20,
        "bb_width_20": bb_width_20,
        "bb_width_pct100": bb_width_pct100,
        "kc_ratio": kc_ratio,
        "bars_since_squeeze": bars_since_squeeze,
        "rsi14": rsi14,
        "rsi14_min_win": rsi14_min_win,
        "ema9": ema9,
        "ema21": ema21,
        "high_52w": high_52w,
        "range_pos_3y": range_pos_3y,
    }


def compute_avwap_from_prefix(
    cum_tpv: np.ndarray,
    cum_vol: np.ndarray,
    start_idx: int,
    end_idx: int,
) -> float:
    """Fast strictly causal Anchored VWAP from prefix sums over `[start_idx, end_idx]`."""
    n = len(cum_vol)
    if start_idx < 0 or end_idx < start_idx or end_idx >= n:
        return math.nan
    num = float(cum_tpv[end_idx] - (cum_tpv[start_idx - 1] if start_idx > 0 else 0.0))
    den = float(cum_vol[end_idx] - (cum_vol[start_idx - 1] if start_idx > 0 else 0.0))
    return (num / den) if den > 1e-9 else math.nan


def compute_anchored_vwap_at(
    highs: np.ndarray,
    lows: np.ndarray,
    closes: np.ndarray,
    vols: np.ndarray,
    start_idx: int,
    end_idx: int,
) -> float:
    """Strictly causal Anchored VWAP from `start_idx` through `end_idx` inclusive."""
    n = len(closes)
    if start_idx < 0 or end_idx < start_idx or end_idx >= n:
        return math.nan
    h_sl = np.asarray(highs[start_idx : end_idx + 1], dtype=float)
    l_sl = np.asarray(lows[start_idx : end_idx + 1], dtype=float)
    c_sl = np.asarray(closes[start_idx : end_idx + 1], dtype=float)
    v_sl = np.asarray(vols[start_idx : end_idx + 1], dtype=float)
    v_sum = float(np.sum(v_sl))
    if v_sum <= 1e-9:
        return math.nan
    tp = (h_sl + l_sl + c_sl) / 3.0
    return float(np.sum(tp * v_sl) / v_sum)


def compute_causal_monthly_trend(
    monthly_df: pd.DataFrame,
    target_dates: list[str],
    sma_period: int = 10,
) -> np.ndarray:
    """Map strictly completed monthly close >= SMA(sma_period) onto `target_dates`."""
    n = len(target_dates)
    if n == 0 or monthly_df.empty:
        return np.ones(n, dtype=bool)

    m_dates = [idx.strftime("%Y-%m-%d") for idx in monthly_df.index]
    m_closes = monthly_df["close"].to_numpy(dtype=float)
    m_sma = compute_sma(monthly_df["close"], sma_period).to_numpy(dtype=float)

    out = np.ones(n, dtype=bool)
    for i, d_str in enumerate(target_dates):
        pos = bisect.bisect_right(m_dates, d_str) - 1
        if pos < 0:
            out[i] = True
        else:
            sma_v = m_sma[pos]
            out[i] = bool(math.isnan(sma_v) or m_closes[pos] >= sma_v)
    return out


# ---------------------------------------------------------------------------
# Wave 3 Sidecar Cache Construction
# ---------------------------------------------------------------------------

def _build_wave3_sidecar_for_item(args: tuple[str, str]) -> tuple[str, dict[str, Any]]:
    sym, json_path_str = args
    rows = json.loads(Path(json_path_str).read_text(encoding="utf-8"))
    daily_df = _normalize_tiingo_rows(rows)
    weekly_df = resample_ohlcv(daily_df, "weekly")
    monthly_df = resample_ohlcv(daily_df, "monthly")
    tape = pickle.loads((TAPES_DIR / f"{sym}.pkl").read_bytes())

    w_dates = [idx.strftime("%Y-%m-%d") for idx in weekly_df.index]
    d_dates = [idx.strftime("%Y-%m-%d") for idx in daily_df.index]
    if w_dates != tape["weekly"]["dates"] or d_dates != tape["daily"]["dates"]:
        raise ValueError(f"Date mismatch between OHLCV and tape for {sym}")

    out_sym: dict[str, Any] = {}
    for tf, df, tf_dates, zig_window in (
        ("weekly", weekly_df, w_dates, 180),
        ("daily", daily_df, d_dates, 360),
    ):
        highs = df["high"].to_numpy(dtype=float)
        lows = df["low"].to_numpy(dtype=float)
        closes = df["close"].to_numpy(dtype=float)
        vols = df["volume"].to_numpy(dtype=float)

        ind = compute_wave3_indicators(df, tf)
        m_above_sma10 = compute_causal_monthly_trend(monthly_df, tf_dates, sma_period=10)
        atr14 = ind["atr14"]

        tp = (highs + lows + closes) / 3.0
        cum_tpv = np.cumsum(tp * vols)
        cum_vol = np.cumsum(vols)

        avwap_w0: dict[int, float] = {}
        avwap_corr_hi: dict[int, float] = {}

        block = tape.get(tf) or {}
        for cp in block.get("checkpoints", []):
            if cp["wave_phase"] not in ("wave_2", "wave_4") and not cp["w3_por"]:
                continue
            t = int(cp["t"])
            w0 = max(0, t + 1 - zig_window)
            h_win = highs[w0 : t + 1]
            l_win = lows[w0 : t + 1]
            c_win = closes[w0 : t + 1]
            a_win = atr14[w0 : t + 1]
            d_win = tf_dates[w0 : t + 1]
            pivots = detect_zigzag_pivots_fast(h_win, l_win, c_win, a_win, "medium", tf, d_win)
            bwc, p0, p1, _p2, p3, _p4, _, _ = _extract_wave_structure(pivots, float(closes[t]), tf)

            if p0 is not None:
                vw0 = compute_avwap_from_prefix(cum_tpv, cum_vol, w0 + p0.idx, t)
                if not math.isnan(vw0):
                    avwap_w0[t] = vw0

            if bwc == 4 and p3 is not None:
                vwc = compute_avwap_from_prefix(cum_tpv, cum_vol, w0 + p3.idx, t)
                if not math.isnan(vwc):
                    avwap_corr_hi[t] = vwc
            elif bwc in (2, 3) and p1 is not None:
                vwc = compute_avwap_from_prefix(cum_tpv, cum_vol, w0 + p1.idx, t)
                if not math.isnan(vwc):
                    avwap_corr_hi[t] = vwc

        out_sym[tf] = {
            **ind,
            "m_above_sma10": m_above_sma10,
            "avwap_w0": avwap_w0,
            "avwap_corr_hi": avwap_corr_hi,
        }

    return sym, out_sym


def _ensure_wave3_sidecars(items: list[tuple[str, str, str, Path]], force_rebuild: bool = False) -> dict[str, Any]:
    if WAVE3_SIDECARS_PATH.exists() and not force_rebuild:
        bundle = pickle.loads(WAVE3_SIDECARS_PATH.read_bytes())
        expected = {sym for sym, _, _, _ in items}
        if bundle.get("version") == "w3_v1" and expected.issubset(bundle.get("tickers", {}).keys()):
            return bundle

    t0 = time.time()
    print(f"Building Wave 3 causal sidecars for {len(items)} tickers -> {WAVE3_SIDECARS_PATH}...")
    work = [(sym, str(jpath)) for sym, _, _, jpath in items]
    workers = min(len(work), os.cpu_count() or 2)
    tickers_w3: dict[str, Any] = {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(_build_wave3_sidecar_for_item, w) for w in work]
        for fut in as_completed(futs):
            sym, data = fut.result()
            tickers_w3[sym] = data

    bundle = {"version": "w3_v1", "tickers": tickers_w3}
    tmp = WAVE3_SIDECARS_PATH.with_suffix(".pkl.tmp")
    tmp.write_bytes(pickle.dumps(bundle, protocol=pickle.HIGHEST_PROTOCOL))
    tmp.replace(WAVE3_SIDECARS_PATH)
    print(f"Wave 3 sidecars ready in {time.time() - t0:.1f}s.")
    return bundle


# ---------------------------------------------------------------------------
# Causal Wave 3 Trade Simulator
# ---------------------------------------------------------------------------

def _simulate_trade_wave3(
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
    rsi14: np.ndarray | None = None,
    ema9: np.ndarray | None = None,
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
    max_risk_pct: float | None = None,
    min_risk_atr: float | None = None,
    early_be_r: float | None = None,
    ratchet_r: float | None = None,
    ratchet_atr_mult: float | None = None,
    stale_bars: int | None = None,
    stale_min_r: float = 0.25,
    runner_horizon_mult: float = 1.0,
    unscaled_horizon: int | None = None,
    runner_horizon: int | None = None,
    w5_climax_exit: bool = False,
) -> dict[str, Any] | None:
    """Strictly causal trade simulator extending Track 1/4 with Track 6 adaptive exit rules."""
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
    if max_risk_pct is not None and (risk / entry_price) > float(max_risk_pct):
        return None
    if min_risk_atr is not None and atr14 is not None and not np.isnan(atr14[t]) and risk < float(min_risk_atr) * float(atr14[t]):
        return None

    effective_target = float(tgt_price) if uncap_3r else min(float(tgt_price), entry_price + 3.0 * risk)
    base_eff_horizon = (2 * long_horizon) if runner_trail is not None else long_horizon
    base_max_exit = min(n - 1, entry_idx + int(round(base_eff_horizon * float(runner_horizon_mult))))
    if unscaled_horizon is not None and runner_horizon is not None:
        max_unscaled_idx = min(n - 1, entry_idx + int(unscaled_horizon))
        max_exit_idx = min(n - 1, entry_idx + int(runner_horizon))
    else:
        max_unscaled_idx = base_max_exit
        max_exit_idx = base_max_exit

    peak_high = entry_price
    trail_peak = entry_price  # Strictly causal prior-bar peak updated AFTER stop/ratchet checks on bar j
    trough_low = entry_price

    use_scale = partial_15r_be or (runner_trail is not None) or (partial_frac != 0.33 or partial_r != 1.5)
    if not use_scale:
        exit_idx = max_exit_idx
        exit_price = float(closes[max_exit_idx])
        outcome = "Horizon Exit"
        be_armed = False
        for j in range(entry_idx, max_exit_idx + 1):
            if highs[j] > peak_high:
                peak_high = float(highs[j])
            if lows[j] < trough_low:
                trough_low = float(lows[j])
            pre_stop = entry_price if (early_be_r is not None and be_armed) else eff_inv
            if closes[j] < pre_stop:
                exit_idx = j
                exit_price = float(closes[j])
                outcome = "Early BE Stop" if (early_be_r is not None and be_armed and exit_price >= eff_inv) else "Invalidated (Close)"
                break
            if highs[j] >= effective_target:
                exit_idx = j
                exit_price = float(effective_target)
                outcome = "Target Hit" if effective_target >= tgt_price * 0.99 else "Target Hit (+3R)"
                break
            if early_be_r is not None and not be_armed and highs[j] >= entry_price + float(early_be_r) * risk:
                be_armed = True
        ret_pct = (exit_price / entry_price - 1.0) * 100.0
        r_mult = (exit_price - entry_price) / max(risk, 1e-9)
    else:
        if runner_trail is not None and ignore_fib_target_on_runner:
            t1_price = entry_price + float(partial_r) * risk
        else:
            t1_price = min(effective_target, entry_price + float(partial_r) * risk)
        scaled = False
        be_armed = False
        rem = 1.0
        realized_ret = 0.0
        realized_r = 0.0
        exit_idx = max_exit_idx
        outcome = "Horizon Exit"

        base_atr_mult = (
            2.5 if runner_trail == "atr25" else (3.0 if runner_trail == "atr30" else (3.5 if runner_trail == "atr35" else 0.0))
        )

        for j in range(entry_idx, max_exit_idx + 1):
            if highs[j] > peak_high:
                peak_high = float(highs[j])
            if lows[j] < trough_low:
                trough_low = float(lows[j])

            if scaled:
                if runner_trail in ("atr25", "atr30", "atr35"):
                    eff_atr_mult = base_atr_mult
                    if ratchet_r is not None and ratchet_atr_mult is not None and trail_peak >= entry_price + float(ratchet_r) * risk:
                        eff_atr_mult = float(ratchet_atr_mult)
                    prev_atr = float(atr14[j - 1]) if (atr14 is not None and j > 0 and not np.isnan(atr14[j - 1])) else math.nan
                    if not math.isnan(prev_atr):
                        trail_stop = max(entry_price, trail_peak - eff_atr_mult * prev_atr)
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

                if (
                    w5_climax_exit
                    and j > entry_idx
                    and rsi14 is not None
                    and ema9 is not None
                    and (not math.isnan(rsi14[j - 1]))
                    and (not math.isnan(rsi14[j]))
                    and (not math.isnan(ema9[j]))
                    and rsi14[j - 1] >= 78.0
                    and rsi14[j] < rsi14[j - 1]
                    and closes[j] < ema9[j]
                ):
                    c_j = float(closes[j])
                    realized_ret += rem * (c_j / entry_price - 1.0) * 100.0
                    realized_r += rem * ((c_j - entry_price) / max(risk, 1e-9))
                    exit_idx = j
                    outcome = "Climax Rollover Exit"
                    rem = 0.0
                    break
            else:
                pre_stop = entry_price if (early_be_r is not None and be_armed) else eff_inv
                if closes[j] < pre_stop:
                    c_j = float(closes[j])
                    realized_ret = (c_j / entry_price - 1.0) * 100.0
                    realized_r = (c_j - entry_price) / max(risk, 1e-9)
                    exit_idx = j
                    outcome = (
                        "Early BE Stop"
                        if (early_be_r is not None and be_armed and c_j >= eff_inv)
                        else "Invalidated (Close)"
                    )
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

            if (
                (not scaled)
                and stale_bars is not None
                and (j - entry_idx) >= int(stale_bars)
                and closes[j] < entry_price + float(stale_min_r) * risk
            ):
                c_j = float(closes[j])
                realized_ret = (c_j / entry_price - 1.0) * 100.0
                realized_r = (c_j - entry_price) / max(risk, 1e-9)
                exit_idx = j
                outcome = "Stale Time Stop"
                rem = 0.0
                break

            if (not scaled) and j >= max_unscaled_idx:
                c_j = float(closes[j])
                realized_ret = (c_j / entry_price - 1.0) * 100.0
                realized_r = (c_j - entry_price) / max(risk, 1e-9)
                exit_idx = j
                outcome = "Horizon Exit"
                rem = 0.0
                break

            # Advance causal prior-bar peak & early-BE latch AFTER checks on bar j
            if (not scaled) and early_be_r is not None and (not be_armed) and highs[j] >= entry_price + float(early_be_r) * risk:
                be_armed = True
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


# ---------------------------------------------------------------------------
# Wave 3 Tape Evaluator
# ---------------------------------------------------------------------------

def _evaluate_wave3_spec(
    tapes: dict[str, dict[str, Any]],
    sidecars_v1: dict[str, Any],
    sidecars_w2: dict[str, Any],
    sidecars_w3: dict[str, Any],
    tf: str,
    spec: dict[str, Any],
) -> dict[str, Any]:
    is_weekly = tf == "weekly"
    long_horizon = 26 if is_weekly else 60
    cooldown = 2 if is_weekly else 6

    spy_reg = sidecars_v1["spy_regime"]
    spy_d_dates = spy_reg["d_dates"]
    spy_w_dates = spy_reg["w_dates"]
    sc1_tickers = sidecars_v1["tickers"]
    sc2_tickers = sidecars_w2["tickers"]
    sc3_tickers = sidecars_w3["tickers"]

    trades: list[dict[str, Any]] = []
    for sym, tdata in sorted(tapes.items()):
        block = tdata.get(tf)
        if not block:
            continue
        sc1 = sc1_tickers[sym][tf]
        sc2 = sc2_tickers[sym][tf]
        sc3 = sc3_tickers[sym][tf]

        opens = block["opens"]
        highs = block["highs"]
        lows = block["lows"]
        closes = block["closes"]
        dates = block["dates"]
        checkpoints = block["checkpoints"]

        atr14 = sc1["atr14"]
        ema20 = sc1["ema20"]
        ema9 = sc3["ema9"]
        ema21 = sc3["ema21"]
        rsi14 = sc3["rsi14"]
        rsi14_min_win = sc3["rsi14_min_win"]
        atr_pct = sc3["atr_pct"]
        atr_pct_sma50 = sc3["atr_pct_sma50"]
        bb_mid_20 = sc3["bb_mid_20"]
        bb_width_pct100 = sc3["bb_width_pct100"]
        kc_ratio = sc3["kc_ratio"]
        bars_since_squeeze = sc3["bars_since_squeeze"]
        high_52w = sc3["high_52w"]
        range_pos_3y = sc3["range_pos_3y"]
        m_above_sma10 = sc3["m_above_sma10"]
        avwap_w0_map = sc3["avwap_w0"]
        avwap_corr_hi_map = sc3["avwap_corr_hi"]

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

            if (
                spec.get("w4_max_retrace") is not None
                and badge == "W4 Support Hold"
                and cp["w4_retrace"] is not None
                and float(cp["w4_retrace"]) > float(spec["w4_max_retrace"])
            ):
                continue

            if spec.get("w2_sweet_min_score") is not None and badge == "W2 Sweet Spot":
                echo_score = (
                    int(sc2["c1_candle"][t])
                    + int(sc2["c2_vol"][t])
                    + int(sc2["c3_rsi_div"][t])
                    + int(sc2["c4_mom"][t])
                    + int(sc2["c5_ma"][t])
                )
                if echo_score < int(spec["w2_sweet_min_score"]):
                    continue

            if spec.get("w2_sweet_require_ema21") and badge == "W2 Sweet Spot":
                e21_v = ema21[t]
                if not np.isnan(e21_v) and closes[t] < e21_v:
                    continue

            # Track 4 / Track 5 SPY Macro Regime checks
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
            if spec.get("require_monthly_sma10") and not bool(m_above_sma10[t]):
                continue
            if spec.get("avoid_htf_weekly_bearish") and bool(cp["htf_weekly_bearish"]):
                continue

            # Track 5 Cross-Principle Indicators
            if spec.get("max_atr_pct_ratio") is not None:
                ap = atr_pct[t]
                aps = atr_pct_sma50[t]
                if (not math.isnan(ap)) and (not math.isnan(aps)) and aps > 1e-12:
                    if ap > float(spec["max_atr_pct_ratio"]) * aps:
                        continue

            if spec.get("avoid_bb_downside_blowoff"):
                bwp = bb_width_pct100[t]
                bbm = bb_mid_20[t]
                if (not math.isnan(bwp)) and (not math.isnan(bbm)) and bwp >= 0.80 and closes[t] < bbm:
                    continue

            if spec.get("max_kc_ratio") is not None:
                kcv = kc_ratio[t]
                if not math.isnan(kcv):
                    sq_lb = int(spec.get("squeeze_lookback", 8 if is_weekly else 15))
                    if not (int(bars_since_squeeze[t]) <= sq_lb or kcv <= float(spec["max_kc_ratio"])):
                        continue

            if spec.get("require_avwap_w0"):
                vw0 = avwap_w0_map.get(t, math.nan)
                if (not math.isnan(vw0)) and closes[t] < 0.98 * vw0:
                    continue

            if spec.get("require_avwap_corr_or_ema21"):
                vwc = avwap_corr_hi_map.get(t, math.nan)
                e21_v = ema21[t]
                if not math.isnan(vwc):
                    recl_vw = closes[t] >= 0.99 * vwc
                    recl_e21 = (not math.isnan(e21_v)) and closes[t] >= e21_v
                    if not (recl_vw or recl_e21):
                        continue

            if spec.get("rsi_bull_floor") is not None:
                rv = rsi14[t]
                rm = rsi14_min_win[t]
                if (not math.isnan(rv)) and rv < float(spec["rsi_bull_floor"]):
                    continue
                if spec.get("rsi_min_floor") is not None and (not math.isnan(rm)) and rm < float(spec["rsi_min_floor"]):
                    continue

            if spec.get("max_ema21_atr_ext") is not None:
                e21_v = ema21[t]
                a14_v = atr14[t]
                if (not math.isnan(e21_v)) and (not math.isnan(a14_v)) and a14_v > 1e-12:
                    if ((closes[t] - e21_v) / a14_v) > float(spec["max_ema21_atr_ext"]):
                        continue
            if spec.get("max_rsi_entry") is not None:
                rv = rsi14[t]
                if (not math.isnan(rv)) and rv > float(spec["max_rsi_entry"]):
                    continue

            if spec.get("min_pct_of_52w_high") is not None:
                h52 = high_52w[t]
                if (not math.isnan(h52)) and h52 > 1e-9 and closes[t] < float(spec["min_pct_of_52w_high"]) * h52:
                    continue

            if spec.get("min_range_pos_3y") is not None:
                rp3 = range_pos_3y[t]
                if (not math.isnan(rp3)) and rp3 < float(spec["min_range_pos_3y"]):
                    continue

            eff_buystop = int(spec.get("buystop_wait", 0))
            if spec.get("w2_sweet_buystop_wait") is not None and badge == "W2 Sweet Spot":
                eff_buystop = int(spec["w2_sweet_buystop_wait"])

            tr = _simulate_trade_wave3(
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
                rsi14=rsi14,
                ema9=ema9,
                buystop_wait=eff_buystop,
                trigger_price=cp["sig_high"],
                partial_15r_be=bool(spec.get("partial_15r_be", True)),
                partial_frac=float(spec.get("partial_frac", 0.33)),
                partial_r=float(spec.get("partial_r", 1.5)),
                atr_stop_buf_mult=float(spec.get("atr_stop_buf_mult", 0.0)),
                min_rr=spec.get("min_rr"),
                runner_trail=spec.get("runner_trail"),
                uncap_3r=bool(spec.get("uncap_3r", False)),
                ignore_fib_target_on_runner=bool(spec.get("ignore_fib_target_on_runner", False)),
                max_risk_pct=spec.get("max_risk_pct"),
                min_risk_atr=spec.get("min_risk_atr"),
                early_be_r=spec.get("early_be_r"),
                ratchet_r=spec.get("ratchet_r"),
                ratchet_atr_mult=spec.get("ratchet_atr_mult"),
                stale_bars=spec.get("stale_bars"),
                stale_min_r=float(spec.get("stale_min_r", 0.25)),
                runner_horizon_mult=float(spec.get("runner_horizon_mult", 1.0)),
                unscaled_horizon=spec.get("unscaled_horizon"),
                runner_horizon=spec.get("runner_horizon"),
                w5_climax_exit=bool(spec.get("w5_climax_exit", False)),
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


# ---------------------------------------------------------------------------
# Wave 3 Long Challengers Catalog (Round 3, Tracks 5 & 6 vs Champion v1.1)
# ---------------------------------------------------------------------------

def _wave3_challengers(tf: str, base_spec: dict[str, Any]) -> list[tuple[str, str, str, dict[str, Any]]]:
    is_weekly = tf == "weekly"

    def _m(**overrides: Any) -> dict[str, Any]:
        d = dict(base_spec)
        d.update(overrides)
        return d

    if is_weekly:
        spy_gc_spec = _m(require_spy_50_gt_200d=True)
        spy_gc_hyp = "Require SPY 50 DMA > 200 DMA on Weekly v1.1 (ATR30 NoCap)"
        spy_dual_spec = _m(require_spy_above_200d=True)
        spy_dual_hyp = "Require SPY close >= 200 DMA on Weekly v1.1"
        htf_sec_spec = _m(require_monthly_sma10=True)
        htf_sec_hyp = "Require causal completed Monthly close >= 10 SMA"

        w2_conf_spec = _m(w2_sweet_buystop_wait=1)
        w2_conf_hyp = "1-bar buy-stop ONLY on W2 Sweet Spot (next open kept on W2 Reversing/W4/POR)"
        w4_guard_spec = _m(w4_max_retrace=0.55)
        w4_guard_hyp = "Require W4 retracement <= 0.55 on W4 Support Hold setups"
        runner_opt1_spec = _m(runner_trail="atr35")
        runner_opt1_hyp = "Widen Chandelier runner trail from 3.0x to 3.5x ATR (NoCap)"
        runner_opt2_spec = _m(runner_trail="ema20")
        runner_opt2_hyp = "Test 20-bar EMA runner trail (NoCap) vs v1.1 3.0x ATR trail"
        ratchet_spec = _m(ratchet_r=3.0, ratchet_atr_mult=1.75)
        ratchet_hyp = "Two-stage runner ratchet: tighten 3.0x -> 1.75x ATR after +3.0R prior peak"
    else:
        spy_gc_spec = _m(require_spy_above_200d=False, require_spy_50_gt_200d=True)
        spy_gc_hyp = "Replace SPY >= 200D with SPY 50 DMA > 200 DMA (Golden Cross) on Daily v1.1"
        spy_dual_spec = _m(require_spy_above_200d=True, require_spy_w_above_50=True)
        spy_dual_hyp = "Require dual SPY regime (SPY >= 200 DMA AND Weekly SPY >= 50 WMA)"
        htf_sec_spec = _m(avoid_htf_weekly_bearish=True)
        htf_sec_hyp = "Skip Daily longs while causal Weekly status is bearish/warning"

        w2_conf_spec = _m(w2_sweet_require_ema21=True)
        w2_conf_hyp = "Require close >= 21 EMA specifically on W2 Sweet Spot setups"
        w4_guard_spec = _m(ewo_struct=True)
        w4_guard_hyp = "Apply Weekly EWO W3 peak & W4 reset gate to Daily v1.1 W4 setups"
        runner_opt1_spec = _m(ignore_fib_target_on_runner=True)
        runner_opt1_hyp = "Remove Fib target cap on Daily ATR25 runner (SPY>=200D + ATR25 NoCap)"
        runner_opt2_spec = _m(runner_trail="atr30", ignore_fib_target_on_runner=True)
        runner_opt2_hyp = "Use 3.0x ATR NoCap runner on Daily (SPY>=200D + ATR30 NoCap)"
        ratchet_spec = _m(ratchet_r=3.0, ratchet_atr_mult=1.50)
        ratchet_hyp = "Two-stage runner ratchet: tighten 2.5x -> 1.50x ATR after +3.0R prior peak"

    return [
        # Track 5 · Cross-Principle Confluence & Macro/HTF Regime
        ("R3_T5_01_VCP_Vol_Contraction", "Track 5 · Cross-Principle Confluence", "Require ATR%/SMA50(ATR%) <= 1.25 (Minervini VCP volatility contraction)", _m(max_atr_pct_ratio=1.25)),
        ("R3_T5_02_BB_No_Downside_Blowoff", "Track 5 · Cross-Principle Confluence", "Skip entries in top-quintile BB(20) expansion while below BB midline", _m(avoid_bb_downside_blowoff=True)),
        ("R3_T5_03_Keltner_Squeeze_Zone", "Track 5 · Cross-Principle Confluence", "Require active or recent (8w/15d) BB/KC TTM Squeeze release zone", _m(max_kc_ratio=1.40, squeeze_lookback=(8 if is_weekly else 15))),
        ("R3_T5_04_AVWAP_Wave0_Hold", "Track 5 · Cross-Principle Confluence", "Require close >= 0.98x Wave-0 Anchored VWAP (cycle anchor support)", _m(require_avwap_w0=True)),
        ("R3_T5_05_AVWAP_CorrHigh_Reclaim", "Track 5 · Cross-Principle Confluence", "Require close >= corrective-high AVWAP (W1/W3) or >= 21 EMA", _m(require_avwap_corr_or_ema21=True)),
        ("R3_T5_06_ConnieBrown_RSI_BullRange", "Track 5 · Cross-Principle Confluence", "Require Connie Brown RSI bull range (RSI >= 40 & recent min >= 32)", _m(rsi_bull_floor=40.0, rsi_min_floor=32.0)),
        ("R3_T5_07_Anti_Overextended_EMA21", "Track 5 · Cross-Principle Confluence", "Skip chasing when > 2.5 ATR above 21 EMA or RSI(14) > 72", _m(max_ema21_atr_ext=2.5, max_rsi_entry=72.0)),
        ("R3_T5_08_Near_52W_High_Floor", "Track 5 · Cross-Principle Confluence", "Require price >= 65% of rolling 52-week high (institutional stage floor)", _m(min_pct_of_52w_high=0.65)),
        ("R3_T5_09_Macro_SPY_GoldenCross", "Track 5 · Cross-Principle Confluence", spy_gc_hyp, spy_gc_spec),
        ("R3_T5_10_Macro_SPY_200D_Or_Dual", "Track 5 · Cross-Principle Confluence", spy_dual_hyp, spy_dual_spec),
        ("R3_T5_11_HTF_Secular_Alignment", "Track 5 · Cross-Principle Confluence", htf_sec_hyp, htf_sec_spec),
        ("R3_T5_12_Macro_3Y_Range_Floor", "Track 5 · Cross-Principle Confluence", "Require price in upper 80% of 3-year range (pos >= 0.20)", _m(min_range_pos_3y=0.20)),
        # Track 6 · Execution & Adaptive Exits
        ("R3_T6_01_W2Sweet_Score_Ge3", "Track 6 · Execution & Adaptive Exits", "Require >= 3/5 Echo reaction checks specifically on W2 Sweet Spot", _m(w2_sweet_min_score=3)),
        ("R3_T6_02_W2Sweet_Confirm", "Track 6 · Execution & Adaptive Exits", w2_conf_hyp, w2_conf_spec),
        ("R3_T6_03_W4_Structure_Guard", "Track 6 · Execution & Adaptive Exits", w4_guard_hyp, w4_guard_spec),
        ("R3_T6_04_Risk_Band_Sanity", "Track 6 · Execution & Adaptive Exits", "Reject wide/micro noise stops (risk <= 30% W / 22% D & risk >= 0.75 ATR)", _m(max_risk_pct=(0.30 if is_weekly else 0.22), min_risk_atr=0.75)),
        ("R3_T6_05_Runner_Width_Or_NoCap", "Track 6 · Execution & Adaptive Exits", runner_opt1_hyp, runner_opt1_spec),
        ("R3_T6_06_Runner_ATR30_Or_EMA20", "Track 6 · Execution & Adaptive Exits", runner_opt2_hyp, runner_opt2_spec),
        ("R3_T6_07_TwoStage_Ratchet_Trail", "Track 6 · Execution & Adaptive Exits", ratchet_hyp, ratchet_spec),
        ("R3_T6_08_Early_BE_Lock_10R", "Track 6 · Execution & Adaptive Exits", "Arm close-based breakeven stop after prior bar reaches +1.0R", _m(early_be_r=1.0)),
        ("R3_T6_09_Stale_Trade_TimeStop", "Track 6 · Execution & Adaptive Exits", "Exit stagnant unscaled trades at 13w/30d if close < +0.25R", _m(stale_bars=(13 if is_weekly else 30), stale_min_r=0.25)),
        ("R3_T6_10_Extended_Runner_Horizon", "Track 6 · Execution & Adaptive Exits", "Tighten unscaled timeout (26w/60d) while extending runner horizon to 78w/180d", _m(unscaled_horizon=(26 if is_weekly else 60), runner_horizon=(78 if is_weekly else 180))),
        ("R3_T6_11_Scale_25pct_At_125R", "Track 6 · Execution & Adaptive Exits", "Scale 25% earlier at +1.25R to let 75% ride the ATR Chandelier runner", _m(partial_frac=0.25, partial_r=1.25)),
        ("R3_T6_12_W5_Climax_Runner_Exit", "Track 6 · Execution & Adaptive Exits", "Exit runner on parabolic RSI(14) >= 78 rollover below 9 EMA", _m(w5_climax_exit=True)),
    ]


# ---------------------------------------------------------------------------
# Track 6B · Bearish Warnings Lab v2 (Dev 90 -> Locked Holdout 89)
# ---------------------------------------------------------------------------

def check_warnings_dev_gate(base: dict[str, Any], cand: dict[str, Any]) -> tuple[bool, list[str]]:
    base_n = int(base.get("n") or 0)
    cand_n = int(cand.get("n") or 0)
    if base_n <= 0 or cand_n <= 0:
        return False, [f"Insufficient warning signals (base_n={base_n}, cand_n={cand_n})"]

    reasons: list[str] = []
    if cand_n < 0.50 * base_n:
        reasons.append(f"n={cand_n} < 50% of baseline n={base_n}")

    b_acc = float(base.get("acc_pct") or 0.0)
    c_acc = float(cand.get("acc_pct") or 0.0)
    b_drop = float(base.get("avg_max_drop") or 0.0)
    c_drop = float(cand.get("avg_max_drop") or 0.0)

    if c_acc < b_acc:
        reasons.append(f"Acc {c_acc:.1f}% < baseline {b_acc:.1f}%")
    if c_drop < b_drop:
        reasons.append(f"AvgDrop -{c_drop:.1f}% < baseline -{b_drop:.1f}%")
    if not ((c_acc >= b_acc + 1.5) or (c_drop >= b_drop + 0.8)):
        reasons.append(f"Lift below +1.5pp Acc / +0.8pp Drop (Acc {c_acc:.1f}% vs {b_acc:.1f}%, Drop -{c_drop:.1f}% vs -{b_drop:.1f}%)")

    if not reasons:
        return True, [f"PASS Dev (Acc {c_acc:.1f}% vs {b_acc:.1f}%, Drop -{c_drop:.1f}% vs -{b_drop:.1f}%, n={cand_n})"]
    return False, reasons


def check_warnings_holdout_gate(base_ho: dict[str, Any], cand_ho: dict[str, Any]) -> tuple[bool, list[str]]:
    base_n = int(base_ho.get("n") or 0)
    cand_n = int(cand_ho.get("n") or 0)
    if base_n <= 0 or cand_n <= 0:
        return False, [f"Insufficient Holdout signals (base_n={base_n}, cand_n={cand_n})"]

    reasons: list[str] = []
    if cand_n < 0.50 * base_n:
        reasons.append(f"Holdout n={cand_n} < 50% of baseline n={base_n}")

    b_acc = float(base_ho.get("acc_pct") or 0.0)
    c_acc = float(cand_ho.get("acc_pct") or 0.0)
    b_drop = float(base_ho.get("avg_max_drop") or 0.0)
    c_drop = float(cand_ho.get("avg_max_drop") or 0.0)

    if c_acc <= b_acc:
        reasons.append(f"Holdout Acc {c_acc:.1f}% <= baseline {b_acc:.1f}%")
    if c_drop < b_drop:
        reasons.append(f"Holdout AvgDrop -{c_drop:.1f}% < baseline -{b_drop:.1f}%")

    if not reasons:
        return True, [f"CANDIDATE_PASS Holdout (Acc {c_acc:.1f}% vs {b_acc:.1f}%, Drop -{c_drop:.1f}% vs -{b_drop:.1f}%, n={cand_n})"]
    return False, reasons


def _eval_warnings_split(
    tapes: dict[str, dict[str, Any]],
    sidecars_v1: dict[str, Any],
    sidecars_w2: dict[str, Any],
    sidecars_w3: dict[str, Any],
    tf: str,
    vid: str,
) -> dict[str, Any]:
    is_weekly = tf == "weekly"
    warn_horizon = 10 if is_weekly else 20
    cooldown = 6 if is_weekly else 18

    spy_reg = sidecars_v1["spy_regime"]
    spy_d_dates = spy_reg["d_dates"]
    sc2_tickers = sidecars_w2["tickers"]
    sc3_tickers = sidecars_w3["tickers"]

    sigs: list[dict[str, Any]] = []
    for sym, tdata in sorted(tapes.items()):
        block = tdata.get(tf)
        if not block:
            continue
        sc2 = sc2_tickers[sym][tf]
        sc3 = sc3_tickers[sym][tf]

        lows = block["lows"]
        closes = block["closes"]
        n = len(closes)
        sk13_arr = sc2["dtosc13_sk"]
        sd13_arr = sc2["dtosc13_sd"]
        ema9_arr = sc3["ema9"]
        ema21_arr = sc3["ema21"]
        rsi14_arr = sc3["rsi14"]

        next_warn = 0
        for cp in block["checkpoints"]:
            t = int(cp["t"])
            if t < next_warn or t + 1 >= n:
                continue

            is_w5 = bool(
                cp["status"] == "bearish"
                and cp["badge"] == "W5 Exhaustion"
                and (cp["ewo_w5_div"] or cp["tl_24_broken"])
            )
            is_wb = bool(cp["status"] == "bearish" and cp["badge"] == "Wave B Trap")
            if not (is_w5 or is_wb):
                continue

            sk13 = sk13_arr[t]
            sd13 = sd13_arr[t]
            sk13_prev = sk13_arr[t - 1] if t >= 1 else math.nan
            e9 = ema9_arr[t]
            e21 = ema21_arr[t]
            rv = rsi14_arr[t]
            rv_prev = rsi14_arr[t - 1] if t >= 1 else math.nan

            sd_idx = bisect.bisect_right(spy_d_dates, cp["date"]) - 1
            spy_above_200d = bool(spy_reg["d_above_200"][sd_idx]) if sd_idx >= 0 else True

            if vid == "R3_WARN_00_Baseline_V1_1":
                ok = True
            elif vid == "R3_WARN_01_DTosc_Bear_Turn":
                if math.isnan(sk13) or math.isnan(sd13) or math.isnan(sk13_prev):
                    ok = True
                else:
                    ok = bool(sk13 < sd13 and sk13 < sk13_prev)
            elif vid == "R3_WARN_02_W5_EMA9_Break":
                ok = is_wb or (is_w5 and (math.isnan(e9) or closes[t] < e9))
            elif vid == "R3_WARN_03_W5_Momentum_Roll":
                if is_wb:
                    ok = True
                else:
                    below_e9 = (not math.isnan(e9)) and closes[t] < e9
                    rsi_roll = (not math.isnan(rv)) and (not math.isnan(rv_prev)) and rv < rv_prev
                    ok = bool(below_e9 or rsi_roll or (math.isnan(e9) and math.isnan(rv)))
            elif vid == "R3_WARN_04_WB_Below_EMA21":
                if is_w5:
                    ok = True
                else:
                    below_e21 = (not math.isnan(e21)) and closes[t] < e21
                    rsi_weak = (not math.isnan(rv)) and rv < 55.0
                    ok = bool(below_e21 or rsi_weak or (math.isnan(e21) and math.isnan(rv)))
            elif vid == "R3_WARN_05_Strict_W5_EMA9_WB_EMA21":
                if is_w5:
                    ok = bool(math.isnan(e9) or closes[t] < e9)
                else:
                    below_e21 = (not math.isnan(e21)) and closes[t] < e21
                    ok = bool((not spy_above_200d) or below_e21)
            elif vid == "R3_WARN_06_SPY_Weak_Or_EMA_Confirm":
                if is_w5:
                    ok = bool(math.isnan(e9) or closes[t] < e9)
                else:
                    dt_bear = (not math.isnan(sk13)) and (not math.isnan(sd13)) and (sk13 < sd13)
                    below_e21 = (not math.isnan(e21)) and closes[t] < e21
                    ok = bool((not spy_above_200d) or (below_e21 and dt_bear))
            else:
                raise ValueError(f"Unknown warning variant: {vid!r}")

            if not ok:
                continue

            warn_price = float(closes[t])
            max_exit = min(n - 1, t + warn_horizon)
            fwd_lows = lows[t + 1 : max_exit + 1]
            fwd_closes = closes[t + 1 : max_exit + 1]
            if len(fwd_lows) == 0:
                continue
            max_drop_pct = (float(np.min(fwd_lows)) / warn_price - 1.0) * 100.0
            end_ret_pct = (float(fwd_closes[-1]) / warn_price - 1.0) * 100.0
            acc = (max_drop_pct <= -8.0) or (end_ret_pct <= -3.0)
            sigs.append({
                "ticker": sym,
                "badge": "Wave B Trap" if is_wb else "W5 Warn",
                "won": acc,
                "drop_avoided": -max_drop_pct,
            })
            next_warn = t + cooldown

    n_w = len(sigs)
    w5_only = [s for s in sigs if s["badge"] == "W5 Warn"]
    wb_only = [s for s in sigs if s["badge"] == "Wave B Trap"]
    return {
        "n": n_w,
        "acc_pct": round(sum(1 for s in sigs if s["won"]) / n_w * 100.0, 1) if n_w else None,
        "avg_max_drop": round(float(np.mean([s["drop_avoided"] for s in sigs])), 1) if n_w else None,
        "w5_n": len(w5_only),
        "w5_acc_pct": round(sum(1 for s in w5_only if s["won"]) / len(w5_only) * 100.0, 1) if w5_only else None,
        "wb_n": len(wb_only),
        "wb_acc_pct": round(sum(1 for s in wb_only if s["won"]) / len(wb_only) * 100.0, 1) if wb_only else None,
    }


def _run_warnings_lab_v2(
    set_a: dict[str, Any],
    dev_tapes: dict[str, Any],
    ho_tapes: dict[str, Any],
    sidecars_v1: dict[str, Any],
    sidecars_w2: dict[str, Any],
    sidecars_w3: dict[str, Any],
) -> None:
    specs = [
        ("R3_WARN_00_Baseline_V1_1", "Production v1.1 warnings (Wave B Trap OR confirmed W5 Exhaustion)", {"baseline": True}),
        ("R3_WARN_01_DTosc_Bear_Turn", "Require Miner DTosc(13,8,5,5) bearish (%SK < %SD & falling)", {"dtosc_bear": True}),
        ("R3_WARN_02_W5_EMA9_Break", "Keep Wave B Trap; W5 Exhaustion additionally requires close < 9 EMA", {"w5_below_ema9": True}),
        ("R3_WARN_03_W5_Momentum_Roll", "Keep Wave B Trap; W5 Exhaustion requires close < 9 EMA OR falling RSI(14)", {"w5_mom_roll": True}),
        ("R3_WARN_04_WB_Below_EMA21", "Keep W5 Exhaustion; Wave B Trap requires close < 21 EMA OR RSI(14) < 55", {"wb_below_ema21_or_rsi55": True}),
        ("R3_WARN_05_Strict_W5_EMA9_WB_EMA21", "W5 requires close < 9 EMA; Wave B requires close < 21 EMA OR SPY < 200D", {"w5_ema9": True, "wb_ema21_or_spy200": True}),
        ("R3_WARN_06_SPY_Weak_Or_EMA_Confirm", "W5 < 9 EMA; Wave B requires SPY < 200D OR (close < 21 EMA & DTosc bearish)", {"w5_ema9": True, "wb_spy_or_ema21_dtosc": True}),
    ]

    for tf in ("weekly", "daily"):
        print(f"\n{'=' * 110}\nTRACK 6B · WARNINGS LAB V2 — {tf.upper()} (DEV 90 FIRST; HOLDOUT 89 ONLY FOR DEV PASSERS)\n{'=' * 110}")
        base_a = _eval_warnings_split(set_a, sidecars_v1, sidecars_w2, sidecars_w3, tf, "R3_WARN_00_Baseline_V1_1")
        base_dev = _eval_warnings_split(dev_tapes, sidecars_v1, sidecars_w2, sidecars_w3, tf, "R3_WARN_00_Baseline_V1_1")
        base_ho = _eval_warnings_split(ho_tapes, sidecars_v1, sidecars_w2, sidecars_w3, tf, "R3_WARN_00_Baseline_V1_1")

        record_experiment({
            "exp_id": "R3_WARN_00_Baseline_V1_1",
            "round": 3,
            "track": "Track 6B · Warnings Lab v2",
            "timeframe": tf,
            "parent_champion": "v1.1",
            "hypothesis": specs[0][1],
            "params": specs[0][2],
            "evaluated_holdout": True,
            "verdict": "ACTIVE_WARNING_BASELINE",
            "dev_passed": True,
            "dev_reasons": ["Production v1.1 warnings baseline"],
            "dev": base_dev,
            "set_a": base_a,
            "holdout": base_ho,
            "holdout_reasons": [f"Baseline Holdout Acc {base_ho['acc_pct']}% / Drop -{base_ho['avg_max_drop']}% (n={base_ho['n']})"],
        }, overwrite=True)
        print(
            f"  {'R3_WARN_00_Baseline_V1_1':35s} | Dev n={base_dev['n']:4d} Acc={base_dev['acc_pct']:4.1f}% "
            f"Drop=-{base_dev['avg_max_drop']:4.1f}% (W5={base_dev['w5_acc_pct']}% WB={base_dev['wb_acc_pct']}%) | ACTIVE_WARNING_BASELINE"
        )
        print(f"    -> HOLDOUT BASELINE             | HO  n={base_ho['n']:4d} Acc={base_ho['acc_pct']:4.1f}% Drop=-{base_ho['avg_max_drop']:4.1f}%")

        for vid, hyp, params in specs[1:]:
            cand_a = _eval_warnings_split(set_a, sidecars_v1, sidecars_w2, sidecars_w3, tf, vid)
            cand_dev = _eval_warnings_split(dev_tapes, sidecars_v1, sidecars_w2, sidecars_w3, tf, vid)
            dev_ok, dev_reasons = check_warnings_dev_gate(base_dev, cand_dev)

            cand_ho: dict[str, Any] | None = None
            ho_reasons: list[str] = []
            if dev_ok:
                cand_ho = _eval_warnings_split(ho_tapes, sidecars_v1, sidecars_w2, sidecars_w3, tf, vid)
                ho_ok, ho_reasons = check_warnings_holdout_gate(base_ho, cand_ho)
                verdict = "CANDIDATE_PASS" if ho_ok else "REJECTED_ON_HOLDOUT"
            else:
                verdict = "REJECTED_ON_DEV"

            record_experiment({
                "exp_id": vid,
                "round": 3,
                "track": "Track 6B · Warnings Lab v2",
                "timeframe": tf,
                "parent_champion": "v1.1",
                "hypothesis": hyp,
                "params": params,
                "evaluated_holdout": bool(dev_ok),
                "verdict": verdict,
                "dev_passed": dev_ok,
                "dev_reasons": dev_reasons,
                "dev": cand_dev,
                "set_a": cand_a,
                "holdout": cand_ho if dev_ok else None,
                "holdout_reasons": ho_reasons if dev_ok else None,
            }, overwrite=True)

            acc_s = f"{cand_dev['acc_pct']:4.1f}%" if cand_dev["acc_pct"] is not None else "n/a"
            drp_s = f"-{cand_dev['avg_max_drop']:4.1f}%" if cand_dev["avg_max_drop"] is not None else "n/a"
            print(
                f"  {vid:35s} | Dev n={cand_dev['n']:4d} Acc={acc_s} Drop={drp_s} "
                f"(W5={cand_dev['w5_acc_pct']}% WB={cand_dev['wb_acc_pct']}%) | {verdict}"
            )
            if dev_ok and cand_ho:
                print(
                    f"    -> HOLDOUT VAULT VERDICT        | HO  n={cand_ho['n']:4d} Acc={cand_ho['acc_pct']:4.1f}% "
                    f"Drop=-{cand_ho['avg_max_drop']:4.1f}% | {'; '.join(ho_reasons)}"
                )


# ---------------------------------------------------------------------------
# Runner & Strict v1.1 Parity Gate
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Run isolated Wave 3 Challengers (Tracks 5 & 6 vs Champion v1.1).")
    parser.add_argument("--rebuild-sidecars", action="store_true", help="Force rebuild Wave 3 sidecar cache.")
    parser.add_argument("--parity-only", action="store_true", help="Only run exact v1.1 Dev parity checks and exit.")
    args = parser.parse_args()

    t0 = time.time()
    items = _discover_work_items()
    sidecars_v1 = _ensure_sidecars(items, force_rebuild=False)
    sidecars_w2 = _ensure_wave2_sidecars(items, force_rebuild=False)
    sidecars_w3 = _ensure_wave3_sidecars(items, force_rebuild=args.rebuild_sidecars)
    set_a, dev_tapes, ho_tapes, _ = _load_tapes_split()
    champions = load_champions(CHAMPIONS_PATH)
    print(f"Loaded SetA={len(set_a)}, Dev={len(dev_tapes)}, Holdout={len(ho_tapes)}")

    for tf in ("weekly", "daily"):
        ch = champions[tf]
        if ch.get("version") != "v1.1":
            raise RuntimeError(f"Expected active Champion v1.1 in {CHAMPIONS_PATH}, got {ch.get('version')!r}")

    # Step 0: Exact Dev parity verification against active v1.1 Champions
    print(f"\n{'=' * 110}\nEXACT v1.1 PARITY VERIFICATION ON DEV (90 TICKERS)\n{'=' * 110}")
    for tf in ("weekly", "daily"):
        ch = champions[tf]
        base_dev = ch["dev"]
        par = _evaluate_wave3_spec(dev_tapes, sidecars_v1, sidecars_w2, sidecars_w3, tf, CHAMPION_SPECS[tf])["all"]
        n_diff = abs(int(par["n"]) - int(base_dev["n"]))
        pf_diff = abs(float(par["pf"]) - float(base_dev["pf"]))
        ret_diff = abs(float(par["avg_ret"]) - float(base_dev["avg_ret"]))
        print(f"[{tf.upper()}] Champion v1.1 | {_fmt_line('Dev', base_dev)}")
        print(f"[{tf.upper()}] Wave3 engine  | {_fmt_line('Dev', par)} | n_diff={n_diff} pf_diff={pf_diff:.4f} ret_diff={ret_diff:.4f}")
        if n_diff != 0 or pf_diff > 0.001 or ret_diff > 0.01:
            raise RuntimeError(
                f"v1.1 Dev parity check failed on {tf}: n_diff={n_diff}, pf_diff={pf_diff:.4f}, ret_diff={ret_diff:.4f}"
            )

    if args.parity_only:
        print(f"\nExact v1.1 parity checks passed in {time.time() - t0:.1f}s.")
        return

    # Step 1: Long Challengers (Tracks 5 & 6 + Conditional Combo)
    for tf in ("weekly", "daily"):
        ch = champions[tf]
        cb_dev_all = ch["dev"]
        cb_dev_bear = ch["dev_bear"]
        cb_ho_all = ch["holdout"]
        cb_ho_bear = ch["holdout_bear"]

        print(f"\n{'=' * 110}\nWAVE 3 CHALLENGERS — {tf.upper()} vs v1.1 CHAMPION (DEV 90 FIRST; LOCKED HOLDOUT 89 ONLY FOR DEV PASSERS)\n{'=' * 110}")

        t5_passers: list[tuple[str, float, float, dict[str, Any]]] = []
        t6_passers: list[tuple[str, float, float, dict[str, Any]]] = []

        def _eval_and_log(exp_id: str, track: str, hyp: str, spec: dict[str, Any]) -> bool:
            res_a = _evaluate_wave3_spec(set_a, sidecars_v1, sidecars_w2, sidecars_w3, tf, spec)
            res_dev = _evaluate_wave3_spec(dev_tapes, sidecars_v1, sidecars_w2, sidecars_w3, tf, spec)

            dev_ok, dev_reasons = check_dev_gate(
                cb_dev_all,
                res_dev["all"],
                res_dev["is_2006_2016"],
                res_dev["oos_2017_2026"],
                cb_dev_bear,
                res_dev["bear_crash"],
            )

            ho_res: dict[str, Any] | None = None
            ho_ok = False
            ho_reasons: list[str] = []
            if dev_ok:
                ho_res = _evaluate_wave3_spec(ho_tapes, sidecars_v1, sidecars_w2, sidecars_w3, tf, spec)
                ho_ok, ho_reasons = check_holdout_gate(
                    cb_ho_all,
                    ho_res["all"],
                    ho_res["is_2006_2016"],
                    ho_res["oos_2017_2026"],
                    cb_ho_bear,
                    ho_res["bear_crash"],
                )
                verdict = "CANDIDATE_PASS" if ho_ok else "REJECTED_ON_HOLDOUT"
            else:
                verdict = "REJECTED_ON_DEV"

            record_experiment({
                "exp_id": exp_id,
                "round": 3,
                "track": track,
                "timeframe": tf,
                "parent_champion": "v1.1",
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
                "holdout": ho_res["all"] if dev_ok and ho_res else None,
                "holdout_is": ho_res["is_2006_2016"] if dev_ok and ho_res else None,
                "holdout_oos": ho_res["oos_2017_2026"] if dev_ok and ho_res else None,
                "holdout_bear": ho_res["bear_crash"] if dev_ok and ho_res else None,
                "holdout_reasons": ho_reasons if dev_ok else None,
            }, overwrite=True)

            pf_v = float(res_dev["all"].get("pf") or 0.0)
            csh_v = float(res_dev["all"].get("cohort_sharpe") or 0.0)
            if dev_ok and exp_id.startswith("R3_T5_"):
                t5_passers.append((exp_id, pf_v, csh_v, spec))
            elif dev_ok and exp_id.startswith("R3_T6_"):
                t6_passers.append((exp_id, pf_v, csh_v, spec))

            print(f"  {exp_id:34s} | {_fmt_line('Dev', res_dev['all'])} | Bear={res_dev['bear_crash']['pf']} | {verdict}")
            if dev_ok and ho_res:
                print(f"    -> HOLDOUT VAULT VERDICT         | {_fmt_line('HO ', ho_res['all'])} | Bear={ho_res['bear_crash']['pf']} | {'; '.join(ho_reasons)}")
            return dev_ok

        for exp_id, track, hyp, spec in _wave3_challengers(tf, CHAMPION_SPECS[tf]):
            _eval_and_log(exp_id, track, hyp, spec)

        if t5_passers and t6_passers:
            t5_passers.sort(key=lambda x: (-x[1], -x[2]))
            t6_passers.sort(key=lambda x: (-x[1], -x[2]))
            best_t5 = t5_passers[0]
            best_t6 = t6_passers[0]
            base_c = CHAMPION_SPECS[tf]
            combo_spec = dict(base_c)
            for src_spec in (best_t5[3], best_t6[3]):
                for k, v in src_spec.items():
                    if k not in base_c or v != base_c[k]:
                        combo_spec[k] = v
            _eval_and_log(
                "R3_W3_COMBO_T5_T6",
                "Wave 3 · T5 + T6 Combo",
                f"Best Dev Track 5 ({best_t5[0]}) + Best Dev Track 6 ({best_t6[0]})",
                combo_spec,
            )

    # Step 2: Track 6B Warnings Lab v2
    _run_warnings_lab_v2(set_a, dev_tapes, ho_tapes, sidecars_v1, sidecars_w2, sidecars_w3)

    # Re-render full Experiment Ledger (preserving champions.json untouched!)
    render_experiment_log(CHAMPIONS_PATH, EXPERIMENTS_PATH, LOG_PATH)
    print(f"\nUpdated {LOG_PATH} (total time {time.time() - t0:.1f}s).")


if __name__ == "__main__":
    main()
