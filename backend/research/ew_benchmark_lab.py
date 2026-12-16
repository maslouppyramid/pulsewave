"""Broad-Market 20-Year (2006-2026) Zero-Lookahead Elliott Wave Benchmark Lab.

Evaluates Package 1 execution triggers, indicator filters, exit management rules,
and classic Elliott Wave guidelines separately on:
  - Set A (Discovery): 32 original watchlist tickers in backend/.cache/hist20y/
  - Set B (Unseen Broad Market): up to 180 stratified tickers in backend/.cache/benchmark20y/

Supports incremental per-ticker causal tape caching (--tape-only) so multi-hour
Tiingo batch fetches pre-compute tapes cleanly as each batch arrives.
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
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.fetch_tiingo import _normalize_tiingo_rows, load_watchlist_groups
from backend.packages.pkg1_backtest import LONG_BADGES, WARNING_BADGES, _point_in_time_ma_hierarchy
from backend.packages.pkg1_elliott_wave import (
    Pivot,
    _detect_rsi_bearish_divergence,
    _evaluate_variant,
    detect_zigzag_pivots,
    fib_extension,
    fib_retrace_ratio,
    should_use_log_scale,
    wave_magnitude,
)
from backend.resample import compute_atr, compute_ema, compute_macd, compute_rsi, compute_sma, resample_ohlcv

HIST20Y_DIR = ROOT_DIR / "backend" / ".cache" / "hist20y"
BENCH20Y_DIR = ROOT_DIR / "backend" / ".cache" / "benchmark20y"
TAPES_DIR = BENCH20Y_DIR / "_tapes"
MANIFEST_PATH = Path(__file__).resolve().parent / "benchmark_universe.json"
REPORT_PATH = BENCH20Y_DIR / "_benchmark_report.json"
LEGACY_SCRATCH_TAPE = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/"
    "jetski_remote_agents_3p_devbox/d7093547-e7d2-4213-863b-ebe4bff6edd2/scratch/ew_lab_tape.pkl"
)


def _era_for_date(dt: str) -> str:
    if dt < "2007-10-01":
        return "2006-2007 (Pre-GFC)"
    if dt <= "2009-06-30":
        return "2007-2009 (GFC Bear)"
    if dt <= "2019-12-31":
        return "2009-2019 (Secular Bull/Chop)"
    if dt <= "2020-12-31":
        return "2020 (COVID Crash & V)"
    if dt <= "2022-12-31":
        return "2021-2022 (Rate-Hike Bear)"
    return "2023-2026 (AI Bull Run)"


def _extract_wave_structure(
    pivots: list[Pivot],
    close: float,
    timeframe: str,
) -> tuple[
    int,
    Pivot | None,
    Pivot | None,
    Pivot | None,
    Pivot | None,
    Pivot | None,
    Pivot | None,
    list[tuple[Pivot, str]],
]:
    """Mirror exact pivot matching logic in pkg1_elliott_wave.py lines 624-832."""
    labeled_pivots: list[tuple[Pivot, str]] = []
    w1_start: Pivot | None = None
    w1_top: Pivot | None = None
    w2_low: Pivot | None = None
    w3_top: Pivot | None = None
    w4_low: Pivot | None = None
    w5_top: Pivot | None = None
    best_wave_count = 0

    if len(pivots) >= 6:
        tail6 = pivots[-6:]
        if (
            tail6[0].kind == "low"
            and tail6[1].price > tail6[0].price
            and tail6[2].price > tail6[0].price * 0.98
            and tail6[3].price > tail6[1].price
            and tail6[4].price > tail6[2].price
        ):
            if tail6[5].price >= tail6[3].price * 0.96:
                w1_start, w1_top, w2_low, w3_top, w4_low, w5_top = tail6
                best_wave_count = 5
            else:
                w1_start, w1_top, w2_low, w3_top, w4_low = tail6[:5]
                best_wave_count = 4
                labeled_pivots = [
                    (w1_start, "0"), (w1_top, "1"), (w2_low, "2"), (w3_top, "3"), (w4_low, "4"),
                ]
        elif (
            tail6[0].kind == "low"
            and tail6[1].price > tail6[0].price
            and tail6[2].price < tail6[1].price
            and tail6[2].price > tail6[0].price
            and tail6[3].price > tail6[2].price
            and tail6[3].price <= tail6[1].price * 1.05
            and tail6[4].price < tail6[3].price
            and tail6[4].price > tail6[0].price
            and tail6[5].price > tail6[4].price
        ):
            w1_start = tail6[0]
            w1_top = tail6[1]
            w2_low = tail6[4]
            best_wave_count = 2
            labeled_pivots = [
                (w1_start, "0"),
                (w1_top, "1"),
                (tail6[2], "A"),
                (tail6[3], "B"),
                (tail6[4], "2 (C)"),
            ]
        elif (
            tail6[0].kind == "high"
            and tail6[1].price < tail6[0].price
            and tail6[2].price > tail6[1].price
            and tail6[2].price < tail6[0].price
            and tail6[3].price < tail6[1].price
            and tail6[4].price > tail6[3].price
            and tail6[4].price < tail6[2].price
            and tail6[5].price <= tail6[3].price * 1.03
        ):
            best_wave_count = -4
            labeled_pivots = [
                (tail6[0], "0"), (tail6[1], "A"), (tail6[2], "B"),
                (tail6[3], "W (C)"), (tail6[4], "X"), (tail6[5], "Y"),
            ]

    if best_wave_count == 0 and len(pivots) >= 5:
        tail5 = pivots[-5:]
        if (
            tail5[0].kind == "low"
            and tail5[1].price > tail5[0].price
            and tail5[2].price > tail5[0].price * 0.98
            and tail5[3].price > tail5[1].price
            and tail5[4].price > tail5[2].price
        ):
            w1_start, w1_top, w2_low, w3_top, w4_low = tail5
            best_wave_count = 4
        elif (
            tail5[0].kind == "low"
            and tail5[1].price > tail5[0].price
            and tail5[2].price < tail5[1].price
            and tail5[2].price > tail5[0].price
            and tail5[3].price > tail5[2].price
            and tail5[3].price <= tail5[1].price * 1.05
            and tail5[4].price < tail5[3].price
            and tail5[4].price > tail5[0].price
        ):
            w1_start = tail5[0]
            w1_top = tail5[1]
            w2_low = tail5[4]
            best_wave_count = 2
            labeled_pivots = [
                (w1_start, "0"), (w1_top, "1"), (tail5[2], "A"), (tail5[3], "B"), (tail5[4], "2 (C)"),
            ]

    if best_wave_count == 0 and len(pivots) >= 4:
        tail4 = pivots[-4:]
        if (
            tail4[0].kind == "low"
            and tail4[1].price > tail4[0].price
            and tail4[2].price > tail4[0].price * 0.98
            and tail4[3].price > tail4[2].price
        ):
            if tail4[3].price >= tail4[1].price * 0.96:
                w1_start, w1_top, w2_low, w3_top = tail4
                best_wave_count = 3
            else:
                w1_start, w1_top, w2_low = tail4[:3]
                best_wave_count = 2
                labeled_pivots = [(w1_start, "0"), (w1_top, "1"), (w2_low, "2")]
        elif (
            tail4[0].kind == "high"
            and tail4[1].price < tail4[0].price
            and tail4[2].price > tail4[1].price
            and tail4[3].price < tail4[2].price
        ):
            if (
                len(pivots) >= 5
                and pivots[-5].kind == "low"
                and pivots[-5].price < tail4[1].price
                and pivots[-5].price < tail4[3].price
            ):
                w1_start = pivots[-5]
                w1_top = tail4[0]
                w2_low = tail4[3]
                best_wave_count = 2
                labeled_pivots = [
                    (w1_start, "0"), (w1_top, "1"), (tail4[1], "A"), (tail4[2], "B"), (tail4[3], "2 (C)"),
                ]
            elif (
                tail4[3].price > tail4[1].price * 1.05
                and (tail4[2].price / max(tail4[1].price, 1e-9) - 1.0) >= 0.20
            ):
                w1_start = tail4[1]
                w1_top = tail4[2]
                w2_low = tail4[3]
                best_wave_count = 2
                labeled_pivots = [(w1_start, "0"), (w1_top, "1"), (w2_low, "2")]
            else:
                best_wave_count = -3
                labeled_pivots = [
                    (tail4[0], "0"), (tail4[1], "A"), (tail4[2], "B"), (tail4[3], "C"),
                ]

    if best_wave_count == 0 and len(pivots) >= 3:
        tail3 = pivots[-3:]
        if tail3[0].kind == "low" and tail3[1].price > tail3[0].price and tail3[2].price > tail3[0].price * 0.97:
            w1_start, w1_top, w2_low = tail3
            best_wave_count = 2
        elif tail3[0].kind == "high" and tail3[1].price < tail3[0].price and tail3[2].price > tail3[1].price:
            wave_a_drop_pct = (tail3[0].price - tail3[1].price) / max(tail3[0].price, 1e-9)
            min_wave_a_drop = 0.12 if timeframe == "weekly" else 0.10
            if (
                wave_a_drop_pct >= min_wave_a_drop
                and tail3[2].price <= tail3[0].price * 1.05
                and close <= tail3[0].price * 1.02
            ):
                best_wave_count = -2
                labeled_pivots = [(tail3[0], "0"), (tail3[1], "A"), (tail3[2], "B")]
            else:
                w1_start, w1_top = tail3[1], tail3[2]
                best_wave_count = 1
                labeled_pivots = [(w1_start, "0"), (w1_top, "1")]

    if best_wave_count == 0 and len(pivots) >= 2:
        tail2 = pivots[-2:]
        if tail2[0].kind == "low" and tail2[1].price > tail2[0].price:
            w1_start, w1_top = tail2
            best_wave_count = 1
            labeled_pivots = [(w1_start, "0"), (w1_top, "1")]
        else:
            best_wave_count = -1
            labeled_pivots = [(tail2[0], "0"), (tail2[1], "A")]

    if not labeled_pivots:
        if best_wave_count == 5 and all([w1_start, w1_top, w2_low, w3_top, w4_low, w5_top]):
            labeled_pivots = [
                (w1_start, "0"), (w1_top, "1"), (w2_low, "2"),
                (w3_top, "3"), (w4_low, "4"), (w5_top, "5"),
            ]  # type: ignore[list-item]
        elif best_wave_count == 4 and all([w1_start, w1_top, w2_low, w3_top, w4_low]):
            labeled_pivots = [
                (w1_start, "0"), (w1_top, "1"), (w2_low, "2"), (w3_top, "3"), (w4_low, "4"),
            ]  # type: ignore[list-item]
        elif best_wave_count == 3 and all([w1_start, w1_top, w2_low, w3_top]):
            labeled_pivots = [
                (w1_start, "0"), (w1_top, "1"), (w2_low, "2"), (w3_top, "3"),
            ]  # type: ignore[list-item]
        elif best_wave_count == 2 and all([w1_start, w1_top, w2_low]):
            labeled_pivots = [(w1_start, "0"), (w1_top, "1"), (w2_low, "2")]  # type: ignore[list-item]

    return best_wave_count, w1_start, w1_top, w2_low, w3_top, w4_low, w5_top, labeled_pivots


def _nanmax(arr: np.ndarray) -> float | None:
    valid = arr[~np.isnan(arr)]
    return float(np.max(valid)) if len(valid) > 0 else None


def _nanmin(arr: np.ndarray) -> float | None:
    valid = arr[~np.isnan(arr)]
    return float(np.min(valid)) if len(valid) > 0 else None


def _compute_w5_baseline_score(
    hist_df: pd.DataFrame,
    hist_rsi: pd.Series,
    ema9_last: float,
    w1_start: Pivot,
    w1_top: Pivot,
    w2_low: Pivot,
    w3_top: Pivot,
    w4_low: Pivot,
    w5_top: Pivot,
    use_log: bool,
) -> int:
    """Compute exact 5-point W5 Exhaustion score matching pkg1_elliott_wave.py lines 1279-1317."""
    bear_rsi_div, _ = _detect_rsi_bearish_divergence(hist_df, hist_rsi, w3_top.idx, w5_top.idx)

    w3_vol = float(hist_df["volume"].iloc[w2_low.idx : w3_top.idx + 1].mean())
    w5_vol = float(hist_df["volume"].iloc[w4_low.idx : w5_top.idx + 1].mean())
    last_bar = hist_df.iloc[-1]
    avg_v20 = max(
        float(hist_df["volume"].tail(21).iloc[:-1].mean()) if len(hist_df) > 21 else w5_vol,
        1.0,
    )
    vol_div = (w5_vol < w3_vol * 0.90) or (float(last_bar["volume"]) > avg_v20 * 2.2)

    method_b_lo = fib_extension(w1_start.price, w3_top.price, w4_low.price, 0.618, use_log)
    method_a = fib_extension(w1_start.price, w1_top.price, w2_low.price, 2.618, use_log)
    fib_target_hit = float(hist_df["high"].tail(8).max()) >= min(method_b_lo, method_a) * 0.96

    o, h, lo, c, v = (
        float(last_bar["open"]), float(last_bar["high"]), float(last_bar["low"]),
        float(last_bar["close"]), float(last_bar["volume"]),
    )
    rng = max(h - lo, 1e-9)
    upper_wick = h - max(o, c)
    heavy_rejection = (v > avg_v20 * 1.45) and ((upper_wick / rng >= 0.42) or (c < o and (o - c) / rng >= 0.45))

    close = float(hist_df["close"].iloc[-1])
    ending_diag = (w4_low.price < w1_top.price * 1.05) or (
        close < ema9_last and close < float(hist_df["high"].tail(10).max()) * 0.94
    )
    return int(bear_rsi_div) + int(vol_div) + int(fib_target_hit) + int(heavy_rejection) + int(ending_diag)


def _lookup_causal(dates_arr: list[str], target_date: str) -> int:
    return bisect.bisect_right(dates_arr, target_date) - 1


def _build_and_save_tape(args: tuple[str, str, str, str, dict[str, Any]]) -> tuple[str, str, int, int]:
    """Compute causal Weekly & Daily checkpoints for one ticker and atomically save its pickle."""
    sym, set_name, group_name, json_path_str, spy_ref = args
    json_path = Path(json_path_str)
    tape_path = TAPES_DIR / f"{sym}.pkl"

    rows = json.loads(json_path.read_text(encoding="utf-8"))
    daily_df = _normalize_tiingo_rows(rows)
    weekly_df = resample_ohlcv(daily_df, "weekly")

    out: dict[str, Any] = {
        "ticker": sym,
        "set_name": set_name,
        "group": group_name,
        "weekly": None,
        "daily": None,
    }

    weekly_dates_eval: list[str] = []
    weekly_records_eval: list[dict[str, Any]] = []

    for tf, df in (("weekly", weekly_df), ("daily", daily_df)):
        n = len(df)
        is_weekly = tf == "weekly"
        warmup = 45 if is_weekly else 140
        min_forward = 8 if is_weekly else 15
        step = 1 if is_weekly else 5
        zig_window = 180 if is_weekly else 360

        opens = df["open"].to_numpy(dtype=float)
        highs = df["high"].to_numpy(dtype=float)
        lows = df["low"].to_numpy(dtype=float)
        closes = df["close"].to_numpy(dtype=float)
        vols = df["volume"].to_numpy(dtype=float)
        dates = [idx.strftime("%Y-%m-%d") for idx in df.index]

        sma50_arr = compute_sma(df["close"], 50).to_numpy(dtype=float)
        sma200_arr = compute_sma(df["close"], 200).to_numpy(dtype=float)
        sma5_arr = compute_sma(df["close"], 5).to_numpy(dtype=float)
        sma35_arr = compute_sma(df["close"], 35).to_numpy(dtype=float)
        with np.errstate(divide="ignore", invalid="ignore"):
            ewo_arr = np.where(np.abs(sma35_arr) > 1e-9, (sma5_arr - sma35_arr) / sma35_arr * 100.0, np.nan)
        avg_vol20_arr = df["volume"].rolling(20, min_periods=5).mean().shift(1).to_numpy(dtype=float)

        rsi_s = compute_rsi(df["close"], 14)
        macd_l_s, macd_sig_s, _ = compute_macd(df["close"])
        ema9_s = compute_ema(df["close"], 9)
        ema21_s = compute_ema(df["close"], 21)
        ema50_s = compute_ema(df["close"], 50)
        ema200_s = compute_ema(df["close"], 200)
        atr_s = compute_atr(df, 14)

        if sym == "SPY":
            mrs_arr = np.full(n, 0.01, dtype=float)
        else:
            spy_dates = spy_ref["w_dates"] if is_weekly else spy_ref["d_dates"]
            spy_cl = spy_ref["w_closes"] if is_weekly else spy_ref["d_closes"]
            mrs_win = 52 if is_weekly else 200
            spy_mapped = np.full(n, np.nan, dtype=float)
            for k, d_str in enumerate(dates):
                pos = bisect.bisect_right(spy_dates, d_str) - 1
                if pos >= 0:
                    spy_mapped[k] = spy_cl[pos]
            ratio_s = pd.Series(closes / np.where(spy_mapped > 0, spy_mapped, np.nan))
            ratio_ma = ratio_s.rolling(mrs_win, min_periods=mrs_win // 2).mean()
            mrs_arr = ((ratio_s / ratio_ma) - 1.0).to_numpy(dtype=float) * 100.0

        checkpoints: list[dict[str, Any]] = []
        if n >= warmup + min_forward + 5:
            start_bar = warmup
            end_bar = n - min_forward
            lb_slope = 6 if is_weekly else 10
            spy_d_dates = spy_ref["d_dates"]
            spy_d_below200 = spy_ref["d_below200"]

            for t in range(start_bar, end_bar, step):
                w0 = max(0, t + 1 - zig_window)
                hist_df = df.iloc[w0 : t + 1]
                hist_len = t + 1 - w0
                end_local = hist_len - 1
                ma_h = _point_in_time_ma_hierarchy(df, tf, sma50_arr, sma200_arr, t)
                precomp = {
                    "dates": dates[w0 : t + 1],
                    "atr": atr_s.iloc[w0 : t + 1],
                    "rsi": rsi_s.iloc[w0 : t + 1],
                    "macd_line": macd_l_s.iloc[w0 : t + 1],
                    "macd_sig": macd_sig_s.iloc[w0 : t + 1],
                    "ema9": ema9_s.iloc[w0 : t + 1],
                    "ema21": ema21_s.iloc[w0 : t + 1],
                    "ema50": ema50_s.iloc[w0 : t + 1],
                    "ema200": ema200_s.iloc[w0 : t + 1],
                }

                snap = _evaluate_variant(
                    df=hist_df,
                    timeframe=tf,
                    sensitivity="medium",
                    allow_diagonal_overlap=False,
                    ma_hierarchy=ma_h,
                    mtf_bullish_div=False,
                    include_history=False,
                    include_backtest=False,
                    precomp=precomp,
                )

                badge = str(snap.get("badge", ""))
                status = str(snap.get("status", "neutral"))
                wave_phase = str(snap.get("wave_phase", ""))
                levels = snap.get("levels", {})
                inv = levels.get("invalidation")
                tgt_zone = levels.get("target_zone")
                tgt_primary = tgt_zone[0] if (isinstance(tgt_zone, list) and len(tgt_zone) >= 1) else levels.get("target")
                tgt_hi = tgt_zone[1] if (isinstance(tgt_zone, list) and len(tgt_zone) >= 2) else levels.get("target")

                c_t = float(closes[t])
                below_50 = bool(not np.isnan(sma50_arr[t]) and c_t < sma50_arr[t])
                below_200 = bool(not np.isnan(sma200_arr[t]) and c_t < sma200_arr[t])
                has_200_lb = bool(t >= lb_slope and not np.isnan(sma200_arr[t]) and not np.isnan(sma200_arr[t - lb_slope]))
                sma200_rising = bool(has_200_lb and sma200_arr[t] > sma200_arr[t - lb_slope])
                has_50_lb = bool(t >= lb_slope and not np.isnan(sma50_arr[t]) and not np.isnan(sma50_arr[t - lb_slope]))
                sma50_rising = bool(has_50_lb and sma50_arr[t] > sma50_arr[t - lb_slope])
                trend_ma_rising = sma200_rising if has_200_lb else sma50_rising

                avg_v20 = float(avg_vol20_arr[t]) if not np.isnan(avg_vol20_arr[t]) else float(np.mean(vols[max(0, t - 20) : t])) if t > 0 else 1.0
                avg_v20 = max(avg_v20, 1.0)
                vol_ratio = float(vols[t]) / avg_v20
                vol3_max_ratio = float(np.max(vols[max(0, t - 2) : t + 1])) / avg_v20
                mrs_val = float(mrs_arr[t]) if not np.isnan(mrs_arr[t]) else None
                ewo_val = float(ewo_arr[t]) if not np.isnan(ewo_arr[t]) else None

                spy_pos = bisect.bisect_right(spy_d_dates, dates[t]) - 1
                spy_below_200 = bool(spy_d_below200[spy_pos]) if spy_pos >= 0 else False

                if is_weekly:
                    htf_above_50wma = not below_50
                    htf_above_200wma = not below_200
                    htf_w200_rising = trend_ma_rising
                    htf_weekly_bearish = (status == "bearish") or (badge in ("W5 Exhaustion", "Wave B Trap", "W–X–Y Alert"))
                else:
                    w_pos = _lookup_causal(weekly_dates_eval, dates[t])
                    if w_pos >= 0:
                        wk = weekly_records_eval[w_pos]
                        htf_above_50wma = not wk["below_50"]
                        htf_above_200wma = not wk["below_200"]
                        htf_w200_rising = wk["trend_ma_rising"]
                        htf_weekly_bearish = (wk["status"] == "bearish") or (wk["badge"] in ("W5 Exhaustion", "Wave B Trap", "W–X–Y Alert"))
                    else:
                        htf_above_50wma = False
                        htf_above_200wma = False
                        htf_w200_rising = False
                        htf_weekly_bearish = False

                pivots = detect_zigzag_pivots(
                    hist_df,
                    sensitivity="medium",
                    timeframe=tf,
                    dates=precomp["dates"],
                    atr_series=precomp["atr"],
                )
                bwc, p0, p1, p2, p3, p4, p5, labeled = _extract_wave_structure(pivots, c_t, tf)
                hist_closes = closes[w0 : t + 1]
                hist_highs = highs[w0 : t + 1]
                hist_lows = lows[w0 : t + 1]
                hist_ewo = ewo_arr[w0 : t + 1]

                r_lo = float(hist_lows[-180:].min())
                r_hi = float(hist_highs[-180:].max())
                use_log = should_use_log_scale(tf, r_lo, r_hi)
                if bwc == 2 and p0 and p1 and p2:
                    use_log = should_use_log_scale(tf, p0.price, p1.price)

                w2_retrace: float | None = None
                w2_time_ratio: float | None = None
                w4_retrace: float | None = None
                alt_violation = False
                ewo_w3_peak_ok = True
                ewo_w4_reset_ok = True
                ewo_w5_div = False
                corr_tl_break = False
                tl_24_broken = False
                w5_eq_target: float | None = None
                w5_base_score: int | None = None

                if p0 and p1 and p2:
                    w2_retrace = fib_retrace_ratio(p0.price, p1.price, p2.price, use_log)
                    w2_time_ratio = (end_local - p1.idx) / max(1, p1.idx - p0.idx)

                if p0 and p1 and p2 and p3:
                    w1_ewo = _nanmax(hist_ewo[p0.idx : p1.idx + 1])
                    w3_ewo = _nanmax(hist_ewo[p2.idx : p3.idx + 1])
                    if w1_ewo is not None and w3_ewo is not None:
                        ewo_w3_peak_ok = w3_ewo > w1_ewo
                    if w3_ewo is not None:
                        w4_ewo_min = _nanmin(hist_ewo[p3.idx : end_local + 1])
                        if w4_ewo_min is not None:
                            ewo_w4_reset_ok = w4_ewo_min <= max(0.0, 0.35 * w3_ewo)

                    if p4:
                        w4_retrace = fib_retrace_ratio(p2.price, p3.price, p4.price, use_log)
                        if w2_retrace is not None and w2_retrace >= 0.55 and w4_retrace > 0.52:
                            alt_violation = True
                        len1 = wave_magnitude(p0.price, p1.price, use_log)
                        len3 = wave_magnitude(p2.price, p3.price, use_log)
                        if bwc == 4 and len1 > 1e-9 and len3 >= 1.618 * len1:
                            w5_eq_target = round(float(fib_extension(p0.price, p1.price, p4.price, 1.0, use_log)), 2)

                        if bwc == 5 and p5:
                            if p5.price >= p3.price * 0.98:
                                w5_ewo = _nanmax(hist_ewo[p4.idx : end_local + 1])
                                if w3_ewo is not None and w5_ewo is not None and w3_ewo > 0:
                                    ewo_w5_div = w5_ewo < w3_ewo * 0.90
                            if p4.idx > p2.idx and p2.price > 0 and p4.price > 0:
                                slope_24 = (math.log(p4.price) - math.log(p2.price)) / (p4.idx - p2.idx)
                                proj_24 = math.exp(math.log(p2.price) + slope_24 * (end_local - p2.idx))
                                tl_24_broken = c_t < proj_24
                            if wave_phase == "wave_5":
                                w5_base_score = _compute_w5_baseline_score(
                                    hist_df, precomp["rsi"], float(precomp["ema9"].iloc[-1]),
                                    p0, p1, p2, p3, p4, p5, use_log,
                                )

                if bwc == 2 and p0 and p1 and p2:
                    if len(labeled) >= 5 and labeled[3][1] == "B" and c_t > labeled[3][0].price:
                        corr_tl_break = True
                    else:
                        hi_start = p1.idx + 2
                        hi_end = end_local - 1
                        if hi_end > hi_start:
                            k_hi = max(range(hi_start, hi_end), key=lambda k: float(hist_highs[k]))
                            h_val = float(hist_highs[k_hi])
                            if h_val < p1.price and k_hi > p1.idx:
                                slope = (h_val - p1.price) / (k_hi - p1.idx)
                                tl_price = p1.price + slope * (end_local - p1.idx)
                                if c_t > tl_price:
                                    corr_tl_break = True

                w3_por = False
                por_inv: float | None = None
                por_target: float | None = None
                if bwc in (2, 3) and p0 and p1 and p2:
                    fresh_w3 = (bwc == 2) or (p3 is not None and (end_local - p3.idx) <= (2 if is_weekly else 6))
                    if (
                        fresh_w3
                        and p2.price > p0.price
                        and w2_retrace is not None
                        and 0.25 <= w2_retrace <= 0.82
                        and float(np.min(hist_closes[p1.idx :])) >= p0.price
                        and c_t > p1.price
                        and c_t <= p1.price * 1.12
                        and float(closes[max(0, t - step)]) <= p1.price * 1.01
                        and (vol_ratio >= 1.20 or vol3_max_ratio >= 1.25)
                        and not (below_50 and below_200)
                    ):
                        w3_por = True
                        por_inv = round(float(p2.price), 2)
                        por_target = round(float(fib_extension(p0.price, p1.price, p2.price, 1.618, use_log)), 2)

                rec = {
                    "t": t,
                    "date": dates[t],
                    "status": status,
                    "badge": badge,
                    "a_plus_setup": bool(snap.get("a_plus_setup", False)),
                    "wave_phase": wave_phase,
                    "bwc": bwc,
                    "inv": float(inv) if inv is not None else None,
                    "tgt": float(tgt_primary) if tgt_primary is not None else None,
                    "tgt_hi": float(tgt_hi) if tgt_hi is not None else None,
                    "sig_high": float(highs[t]),
                    "sig_low": float(lows[t]),
                    "prev2_low": float(np.min(lows[max(0, t - 1) : t + 1])),
                    "close": c_t,
                    "below_50": below_50,
                    "below_200": below_200,
                    "sma200_rising": sma200_rising,
                    "trend_ma_rising": trend_ma_rising,
                    "mrs": mrs_val,
                    "ewo": ewo_val,
                    "vol_ratio": vol_ratio,
                    "vol3_max_ratio": vol3_max_ratio,
                    "spy_below_200": spy_below_200,
                    "htf_above_50wma": htf_above_50wma,
                    "htf_above_200wma": htf_above_200wma,
                    "htf_w200_rising": htf_w200_rising,
                    "htf_weekly_bearish": htf_weekly_bearish,
                    "ewo_w3_peak_ok": ewo_w3_peak_ok,
                    "ewo_w4_reset_ok": ewo_w4_reset_ok,
                    "ewo_w5_div": ewo_w5_div,
                    "w2_retrace": w2_retrace,
                    "w2_time_ratio": w2_time_ratio,
                    "w4_retrace": w4_retrace,
                    "alt_violation": alt_violation,
                    "corr_tl_break": corr_tl_break,
                    "tl_24_broken": tl_24_broken,
                    "w3_por": w3_por,
                    "por_inv": por_inv,
                    "por_target": por_target,
                    "w5_eq_target": w5_eq_target,
                    "w5_base_score": w5_base_score,
                }
                checkpoints.append(rec)
                if is_weekly:
                    weekly_dates_eval.append(dates[t])
                    weekly_records_eval.append(rec)

        out[tf] = {
            "opens": opens,
            "highs": highs,
            "lows": lows,
            "closes": closes,
            "dates": dates,
            "checkpoints": checkpoints,
        }

    tmp_tape = tape_path.with_suffix(".pkl.tmp")
    tmp_tape.write_bytes(pickle.dumps(out, protocol=pickle.HIGHEST_PROTOCOL))
    tmp_tape.replace(tape_path)
    wc = len(out["weekly"]["checkpoints"]) if out["weekly"] else 0
    dc = len(out["daily"]["checkpoints"]) if out["daily"] else 0
    return sym, set_name, wc, dc


def _simulate_long_trade(
    opens: np.ndarray,
    highs: np.ndarray,
    lows: np.ndarray,
    closes: np.ndarray,
    dates: list[str],
    t: int,
    inv_price: float,
    tgt_price: float,
    long_horizon: int,
    buystop_wait: int = 0,
    trigger_price: float | None = None,
    partial_15r_be: bool = False,
) -> dict[str, Any] | None:
    """Execute one trade from checkpoint t with strict zero-lookahead entry & exits."""
    n = len(closes)
    if t + 1 >= n:
        return None

    if buystop_wait <= 0:
        entry_idx = t + 1
        entry_price = float(opens[entry_idx])
    else:
        assert trigger_price is not None
        filled_idx: int | None = None
        filled_price = 0.0
        for w in range(1, buystop_wait + 1):
            j = t + w
            if j >= n:
                break
            o_j = float(opens[j])
            if o_j <= inv_price:
                return None
            if float(highs[j]) > trigger_price:
                filled_idx = j
                filled_price = max(o_j, trigger_price)
                break
            if float(closes[j]) < inv_price:
                return None
        if filled_idx is None:
            return None
        entry_idx = filled_idx
        entry_price = filled_price

    if not (entry_price > inv_price * 1.02 and tgt_price > entry_price * 1.05):
        return None

    risk = entry_price - inv_price
    effective_target = min(tgt_price, entry_price + 3.0 * risk)
    max_exit_idx = min(n - 1, entry_idx + long_horizon)

    peak_high = entry_price
    trough_low = entry_price

    if not partial_15r_be:
        exit_idx = max_exit_idx
        exit_price = float(closes[max_exit_idx])
        outcome = "Horizon Exit"
        for j in range(entry_idx, max_exit_idx + 1):
            if highs[j] > peak_high:
                peak_high = float(highs[j])
            if lows[j] < trough_low:
                trough_low = float(lows[j])
            if closes[j] < inv_price:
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
        t1_price = min(effective_target, entry_price + 1.5 * risk)
        scaled = False
        rem = 1.0
        realized_ret = 0.0
        realized_r = 0.0
        exit_idx = max_exit_idx
        outcome = "Horizon Exit"
        for j in range(entry_idx, max_exit_idx + 1):
            if highs[j] > peak_high:
                peak_high = float(highs[j])
            if lows[j] < trough_low:
                trough_low = float(lows[j])
            if scaled:
                if closes[j] < entry_price:
                    c_j = float(closes[j])
                    realized_ret += rem * (c_j / entry_price - 1.0) * 100.0
                    realized_r += rem * ((c_j - entry_price) / max(risk, 1e-9))
                    exit_idx = j
                    outcome = "Breakeven Stop"
                    rem = 0.0
                    break
            else:
                if closes[j] < inv_price:
                    c_j = float(closes[j])
                    realized_ret = (c_j / entry_price - 1.0) * 100.0
                    realized_r = (c_j - entry_price) / max(risk, 1e-9)
                    exit_idx = j
                    outcome = "Invalidated (Close)"
                    rem = 0.0
                    break
            if (not scaled) and highs[j] >= t1_price:
                if highs[j] >= effective_target and t1_price >= effective_target * 0.999:
                    realized_ret = (effective_target / entry_price - 1.0) * 100.0
                    realized_r = (effective_target - entry_price) / max(risk, 1e-9)
                    exit_idx = j
                    outcome = "Target Hit"
                    rem = 0.0
                    break
                realized_ret += 0.33 * (t1_price / entry_price - 1.0) * 100.0
                realized_r += 0.33 * ((t1_price - entry_price) / max(risk, 1e-9))
                rem = 0.67
                scaled = True
            if highs[j] >= effective_target:
                realized_ret += rem * (effective_target / entry_price - 1.0) * 100.0
                realized_r += rem * ((effective_target - entry_price) / max(risk, 1e-9))
                exit_idx = j
                outcome = "Target Hit" if effective_target >= tgt_price * 0.99 else "Target Hit (+3R)"
                rem = 0.0
                break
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
        "inv_price": round(inv_price, 2),
        "tgt_price": round(effective_target, 2),
        "return_pct": round(ret_pct, 2),
        "r_multiple": round(r_mult, 3),
        "mfe_pct": round(mfe_pct, 1),
        "mae_pct": round(mae_pct, 1),
        "outcome": outcome,
        "won": ret_pct > 0.0,
    }


def _summarize_trades(trades: list[dict[str, Any]]) -> dict[str, Any]:
    if not trades:
        return {
            "n": 0, "win_rate": None, "avg_ret": None, "med_ret": None,
            "avg_r": None, "pf": None, "inv_pct": None, "max_consec_loss": 0,
            "cohort_months": 0, "cohort_win_pct": None, "cohort_avg_ret": None,
            "cohort_sharpe": None, "cohort_max_dd_pct": None,
        }
    rets = [t["return_pct"] for t in trades]
    rmuls = [t["r_multiple"] for t in trades]
    wins = sum(1 for t in trades if t["won"])
    invs = sum(1 for t in trades if "Invalidated" in t["outcome"])
    gw = sum(r for r in rets if r > 0)
    gl = abs(sum(r for r in rets if r < 0))
    pf = round(gw / gl, 2) if gl > 0 else (99.0 if gw > 0 else None)

    chron = sorted(trades, key=lambda x: (x["entry_date"], x["ticker"]))
    max_cl = 0
    cur_cl = 0
    for tr in chron:
        if not tr["won"]:
            cur_cl += 1
            max_cl = max(max_cl, cur_cl)
        else:
            cur_cl = 0

    # De-clustered Equal-Weight Monthly Cohort Stats
    by_month: dict[str, list[float]] = defaultdict(list)
    for tr in trades:
        by_month[tr["entry_date"][:7]].append(float(tr["return_pct"]))
    sorted_months = sorted(by_month.keys())
    m_rets = [float(np.mean(by_month[m])) for m in sorted_months]
    c_months = len(m_rets)
    c_win_pct = round(sum(1 for r in m_rets if r > 0) / c_months * 100.0, 1) if c_months else None
    c_avg_ret = round(float(np.mean(m_rets)), 2) if c_months else None
    if c_months >= 2:
        std_m = float(np.std(m_rets, ddof=1))
        c_sharpe = round((float(np.mean(m_rets)) / std_m) * math.sqrt(12.0), 2) if std_m > 1e-9 else None
    else:
        c_sharpe = None

    equity = 1.0
    peak = 1.0
    max_dd = 0.0
    for mr in m_rets:
        equity *= max(0.01, 1.0 + mr / 100.0)
        peak = max(peak, equity)
        dd = (equity / peak - 1.0) * 100.0
        max_dd = min(max_dd, dd)

    return {
        "n": len(trades),
        "win_rate": round(wins / len(trades) * 100.0, 1),
        "avg_ret": round(float(np.mean(rets)), 2),
        "med_ret": round(float(np.median(rets)), 2),
        "avg_r": round(float(np.mean(rmuls)), 3),
        "pf": pf,
        "inv_pct": round(invs / len(trades) * 100.0, 1),
        "max_consec_loss": max_cl,
        "cohort_months": c_months,
        "cohort_win_pct": c_win_pct,
        "cohort_avg_ret": c_avg_ret,
        "cohort_sharpe": c_sharpe,
        "cohort_max_dd_pct": round(max_dd, 1),
    }


def _run_experiment(
    tapes: dict[str, dict[str, Any]],
    tf: str,
    spec: dict[str, Any],
) -> dict[str, Any]:
    is_weekly = tf == "weekly"
    long_horizon = 26 if is_weekly else 60
    cooldown = 2 if is_weekly else 6
    trades: list[dict[str, Any]] = []

    for sym, tdata in sorted(tapes.items()):
        block = tdata.get(tf)
        if not block:
            continue
        opens = block["opens"]
        highs = block["highs"]
        lows = block["lows"]
        closes = block["closes"]
        dates = block["dates"]
        checkpoints = block["checkpoints"]

        next_allowed = 0
        for cp in checkpoints:
            t = cp["t"]
            if t < next_allowed:
                continue

            mode = spec.get("mode", "pullback")
            is_por_trade = False
            badge = cp["badge"]
            inv = cp["inv"]
            tgt = cp["tgt"]

            if mode == "por_only":
                if not cp["w3_por"]:
                    continue
                is_por_trade = True
                badge = "W3 Breakout"
                inv = cp["por_inv"]
                tgt = cp["por_target"]
            elif mode == "pullback_plus_por":
                pullback_ok = cp["status"] == "bullish" and badge in LONG_BADGES
                if pullback_ok:
                    pass
                elif cp["w3_por"]:
                    is_por_trade = True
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

            if spec.get("w4_only") and badge != "W4 Support Hold":
                continue

            if spec.get("htf_lock"):
                if not is_weekly:
                    if not cp["htf_above_50wma"] or cp["htf_weekly_bearish"]:
                        continue
                else:
                    if cp["below_50"]:
                        continue

            if spec.get("mansfield_rs") and (cp["mrs"] is None or cp["mrs"] <= 0.0):
                continue

            if spec.get("rising_200") and not cp["trend_ma_rising"]:
                continue

            if (
                spec.get("ewo_struct")
                and badge == "W4 Support Hold"
                and not (cp["ewo_w3_peak_ok"] and cp["ewo_w4_reset_ok"])
            ):
                continue

            if spec.get("alt_time"):
                if badge in ("A+ Setup", "W2 Sweet Spot", "W2 Reversing"):
                    if cp["w2_time_ratio"] is not None and cp["w2_time_ratio"] < 0.25:
                        continue
                elif badge == "W4 Support Hold" and cp["alt_violation"]:
                    continue

            if (
                spec.get("channel_w2")
                and badge in ("A+ Setup", "W2 Sweet Spot", "W2 Reversing")
                and not cp["corr_tl_break"]
            ):
                continue

            if spec.get("eq_w4") and badge == "W4 Support Hold" and cp["w5_eq_target"] is not None:
                tgt = min(tgt, cp["w5_eq_target"])

            if spec.get("miner_stop"):
                inv = max(inv, cp["prev2_low"] * 0.995)

            tr = _simulate_long_trade(
                opens=opens,
                highs=highs,
                lows=lows,
                closes=closes,
                dates=dates,
                t=t,
                inv_price=inv,
                tgt_price=tgt,
                long_horizon=long_horizon,
                buystop_wait=int(spec.get("buystop_wait", 0)),
                trigger_price=cp["sig_high"],
                partial_15r_be=bool(spec.get("partial_15r_be", False)),
            )
            if tr is None:
                continue

            tr["ticker"] = sym
            tr["group"] = tdata["group"]
            tr["signal_date"] = cp["date"]
            tr["badge"] = badge
            tr["is_por"] = is_por_trade
            tr["era"] = _era_for_date(cp["date"])
            tr["spy_below_200"] = cp["spy_below_200"]
            trades.append(tr)
            next_allowed = tr["exit_idx"] + cooldown

    is_trades = [tr for tr in trades if tr["signal_date"] <= "2016-12-31"]
    oos_trades = [tr for tr in trades if tr["signal_date"] >= "2017-01-01"]
    bear_trades = [
        tr for tr in trades
        if tr["era"] in ("2007-2009 (GFC Bear)", "2021-2022 (Rate-Hike Bear)")
    ]
    bull_trades = [
        tr for tr in trades
        if tr["era"] not in ("2007-2009 (GFC Bear)", "2021-2022 (Rate-Hike Bear)")
    ]

    by_group: dict[str, Any] = {}
    for g in sorted({tr["group"] for tr in trades}):
        by_group[g] = _summarize_trades([tr for tr in trades if tr["group"] == g])

    by_badge: dict[str, Any] = {}
    for b in sorted({tr["badge"] for tr in trades}):
        by_badge[b] = _summarize_trades([tr for tr in trades if tr["badge"] == b])

    return {
        "all": _summarize_trades(trades),
        "is_2006_2016": _summarize_trades(is_trades),
        "oos_2017_2026": _summarize_trades(oos_trades),
        "bear_crash": _summarize_trades(bear_trades),
        "bull_other": _summarize_trades(bull_trades),
        "by_group": by_group,
        "by_badge": by_badge,
    }


def _run_warnings_lab(tapes: dict[str, dict[str, Any]], tf: str) -> dict[str, Any]:
    is_weekly = tf == "weekly"
    warn_horizon = 10 if is_weekly else 20
    cooldown = 6 if is_weekly else 18

    variants = {
        "W0_Baseline": lambda cp: cp["status"] == "bearish" and cp["badge"] in WARNING_BADGES,
        "W1_Plus_EWO_Div_Ge3": lambda cp: (
            (cp["status"] == "bearish" and cp["badge"] == "Wave B Trap")
            or (
                cp["wave_phase"] == "wave_5"
                and cp["w5_base_score"] is not None
                and (cp["w5_base_score"] + int(cp["ewo_w5_div"])) >= 3
            )
        ),
        "W2_Plus_24TL_Ge3": lambda cp: (
            (cp["status"] == "bearish" and cp["badge"] == "Wave B Trap")
            or (
                cp["wave_phase"] == "wave_5"
                and cp["w5_base_score"] is not None
                and (cp["w5_base_score"] + int(cp["tl_24_broken"])) >= 3
            )
        ),
        "W3_Plus_Both_Ge3": lambda cp: (
            (cp["status"] == "bearish" and cp["badge"] == "Wave B Trap")
            or (
                cp["wave_phase"] == "wave_5"
                and cp["w5_base_score"] is not None
                and (cp["w5_base_score"] + int(cp["ewo_w5_div"]) + int(cp["tl_24_broken"])) >= 3
            )
        ),
        "W4_Strict_W5_Confirmed": lambda cp: (
            (cp["status"] == "bearish" and cp["badge"] == "Wave B Trap")
            or (
                cp["status"] == "bearish"
                and cp["badge"] == "W5 Exhaustion"
                and (cp["ewo_w5_div"] or cp["tl_24_broken"])
            )
        ),
    }

    res: dict[str, Any] = {}
    for vid, pred in variants.items():
        sigs: list[dict[str, Any]] = []
        for sym, tdata in sorted(tapes.items()):
            block = tdata.get(tf)
            if not block:
                continue
            lows = block["lows"]
            closes = block["closes"]
            n = len(closes)
            next_warn = 0
            for cp in block["checkpoints"]:
                t = cp["t"]
                if t < next_warn:
                    continue
                if not pred(cp) or t + 1 >= n:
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
                    "badge": "Wave B Trap" if cp["badge"] == "Wave B Trap" else "W5 Warn",
                    "won": acc,
                    "drop_avoided": -max_drop_pct,
                })
                next_warn = t + cooldown

        n_w = len(sigs)
        w5_only = [s for s in sigs if s["badge"] == "W5 Warn"]
        wb_only = [s for s in sigs if s["badge"] == "Wave B Trap"]
        res[vid] = {
            "n": n_w,
            "acc_pct": round(sum(1 for s in sigs if s["won"]) / n_w * 100.0, 1) if n_w else None,
            "avg_max_drop": round(float(np.mean([s["drop_avoided"] for s in sigs])), 1) if n_w else None,
            "w5_n": len(w5_only),
            "w5_acc_pct": round(sum(1 for s in w5_only if s["won"]) / len(w5_only) * 100.0, 1) if w5_only else None,
            "wb_n": len(wb_only),
            "wb_acc_pct": round(sum(1 for s in wb_only if s["won"]) / len(wb_only) * 100.0, 1) if wb_only else None,
        }
    return res


def _discover_work_items() -> list[tuple[str, str, str, Path]]:
    """Return list of (sym, set_name, group_name, json_path) for Set A & Set B."""
    wl_groups = load_watchlist_groups(ROOT_DIR / "watchlist.json")
    sym_wl_group: dict[str, str] = {}
    for g in wl_groups:
        for s in g["tickers"]:  # type: ignore[attr-defined]
            sym_wl_group[str(s).upper()] = str(g["name"])

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    sym_bench_bucket: dict[str, str] = {}
    for b in manifest["buckets"]:
        for s in b["tickers"]:
            sym_bench_bucket[str(s).upper()] = str(b["name"])
    for bk in manifest.get("backup_tickers", []):
        sym_bench_bucket[str(bk["ticker"]).upper()] = str(bk["bucket"])

    items: list[tuple[str, str, str, Path]] = []
    seen: set[str] = set()

    if HIST20Y_DIR.exists():
        for p in sorted(HIST20Y_DIR.glob("*.json")):
            if p.name.startswith("_"):
                continue
            sym = p.stem.upper()
            seen.add(sym)
            items.append((sym, "SetA", sym_wl_group.get(sym, "Watchlist"), p))

    if BENCH20Y_DIR.exists():
        for p in sorted(BENCH20Y_DIR.glob("*.json")):
            if p.name.startswith("_"):
                continue
            sym = p.stem.upper()
            if sym in seen:
                continue
            seen.add(sym)
            items.append((sym, "SetB", sym_bench_bucket.get(sym, "Other"), p))

    return items


def _ensure_all_tapes(items: list[tuple[str, str, str, Path]]) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    TAPES_DIR.mkdir(parents=True, exist_ok=True)

    # Bootstrap Set A tapes from verified legacy scratch cache if individual per-ticker files don't exist yet
    if LEGACY_SCRATCH_TAPE.exists():
        missing_seta = [sym for sym, sname, _, _ in items if sname == "SetA" and not (TAPES_DIR / f"{sym}.pkl").exists()]
        if missing_seta:
            legacy = pickle.loads(LEGACY_SCRATCH_TAPE.read_bytes())
            boot_count = 0
            for sym, sname, gname, _ in items:
                if sname != "SetA":
                    continue
                tpath = TAPES_DIR / f"{sym}.pkl"
                if not tpath.exists() and sym in legacy:
                    obj = dict(legacy[sym])
                    obj["set_name"] = "SetA"
                    obj["group"] = gname
                    tmp = tpath.with_suffix(".pkl.tmp")
                    tmp.write_bytes(pickle.dumps(obj, protocol=pickle.HIGHEST_PROTOCOL))
                    tmp.replace(tpath)
                    boot_count += 1
            if boot_count:
                print(f"Bootstrapped {boot_count} Set A tapes into {TAPES_DIR}")

    to_compute = [
        (sym, sname, gname, str(jpath))
        for sym, sname, gname, jpath in items
        if not (TAPES_DIR / f"{sym}.pkl").exists()
    ]

    if to_compute:
        spy_path = HIST20Y_DIR / "SPY.json"
        if not spy_path.exists():
            raise FileNotFoundError(f"SPY reference file missing at {spy_path}")
        spy_rows = json.loads(spy_path.read_text(encoding="utf-8"))
        spy_d_df = _normalize_tiingo_rows(spy_rows)
        spy_w_df = resample_ohlcv(spy_d_df, "weekly")
        spy_d_sma200 = compute_sma(spy_d_df["close"], 200).to_numpy(dtype=float)
        spy_d_closes = spy_d_df["close"].to_numpy(dtype=float)
        spy_d_below200 = [
            bool(not np.isnan(spy_d_sma200[k]) and spy_d_closes[k] < spy_d_sma200[k])
            for k in range(len(spy_d_df))
        ]
        spy_ref = {
            "d_dates": [idx.strftime("%Y-%m-%d") for idx in spy_d_df.index],
            "d_closes": spy_d_closes,
            "d_below200": spy_d_below200,
            "w_dates": [idx.strftime("%Y-%m-%d") for idx in spy_w_df.index],
            "w_closes": spy_w_df["close"].to_numpy(dtype=float),
        }

        workers = min(len(to_compute), os.cpu_count() or 2)
        print(f"Building zero-lookahead tapes for {len(to_compute)} untaped tickers ({workers} workers)...")
        work = [(sym, sname, gname, jpath, spy_ref) for sym, sname, gname, jpath in to_compute]
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(_build_and_save_tape, w) for w in work]
            for idx, fut in enumerate(as_completed(futs), start=1):
                sym, sname, wc, dc = fut.result()
                print(f"  [{idx:3d}/{len(to_compute)}] taped {sym:6s} ({sname}): W={wc:4d} D={dc:4d}")

    set_a: dict[str, dict[str, Any]] = {}
    set_b: dict[str, dict[str, Any]] = {}
    for sym, sname, gname, _ in items:
        obj = pickle.loads((TAPES_DIR / f"{sym}.pkl").read_bytes())
        obj["set_name"] = sname
        obj["group"] = gname
        if sname == "SetA":
            set_a[sym] = obj
        else:
            set_b[sym] = obj
    return set_a, set_b


def _fmt_short(st: dict[str, Any]) -> str:
    if not st or st["n"] == 0:
        return "n=   0"
    cs = f"{st['cohort_sharpe']:+4.2f}" if st["cohort_sharpe"] is not None else " n/a"
    return (
        f"n={st['n']:4d} | Win={st['win_rate']:5.1f}% | Ret={st['avg_ret']:+6.2f}% | "
        f"R={st['avg_r']:+5.2f} | PF={st['pf']:4.2f} | Inv={st['inv_pct']:4.1f}% | "
        f"cWin={st['cohort_win_pct']:4.1f}% cSh={cs} cDD={st['cohort_max_dd_pct']:5.1f}%"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run or pre-tape broad-market 20Y Elliott Wave benchmark.")
    parser.add_argument("--tape-only", action="store_true", help="Only build missing per-ticker tapes and exit.")
    args = parser.parse_args()

    t0 = time.time()
    items = _discover_work_items()
    set_a, set_b = _ensure_all_tapes(items)
    print(f"Tapes ready in {time.time() - t0:.1f}s -> Set A={len(set_a)} tickers, Set B={len(set_b)} tickers")

    if args.tape_only:
        return

    experiments = [
        ("E0_Baseline", {"mode": "pullback"}),
        ("E1_BuyStop_1b", {"mode": "pullback", "buystop_wait": 1}),
        ("E2_BuyStop_3b", {"mode": "pullback", "buystop_wait": 3}),
        ("E3_HTF_Lock", {"mode": "pullback", "htf_lock": True}),
        ("E4_Mansfield_RS", {"mode": "pullback", "mansfield_rs": True}),
        ("E5_Rising_200SMA", {"mode": "pullback", "rising_200": True}),
        ("E6a_EWO_Struct_All", {"mode": "pullback", "ewo_struct": True}),
        ("E6b_EWO_Struct_W4Only", {"mode": "pullback", "w4_only": True, "ewo_struct": True}),
        ("E6c_W4_Baseline", {"mode": "pullback", "w4_only": True}),
        ("E7_Alternation_Time", {"mode": "pullback", "alt_time": True}),
        ("E8_Channel_W2_Break", {"mode": "pullback", "channel_w2": True}),
        ("E9a_W3_POR_Open", {"mode": "por_only", "buystop_wait": 0}),
        ("E9a_W3_POR_BuyStop3b", {"mode": "por_only", "buystop_wait": 3}),
        ("E9b_Pullbacks_BS3b_Plus_POR", {"mode": "pullback_plus_por", "buystop_wait": 3}),
        ("E10a_Eq_W4_Target_W4Only", {"mode": "pullback", "w4_only": True, "eq_w4": True}),
        ("E10b_Eq_W4_Target_All", {"mode": "pullback", "eq_w4": True}),
        ("E11_Exit_33pct_1.5R_CloseBE", {"mode": "pullback", "partial_15r_be": True}),
        ("E12_Miner_SwingLow_Stop_BS3b", {"mode": "pullback", "buystop_wait": 3, "miner_stop": True}),
        # Fixed Multi-Rule Candidates (Identical rules across Set A Discovery & Set B Unseen)
        ("E13a_Combo_Bal_PureEntry", {"mode": "pullback", "buystop_wait": 3, "htf_lock": True, "alt_time": True, "channel_w2": True}),
        ("E13b_Combo_Bal_PlusExit", {"mode": "pullback", "buystop_wait": 3, "htf_lock": True, "alt_time": True, "channel_w2": True, "partial_15r_be": True}),
        ("E13c_Combo_Bal_BS1b_Pure", {"mode": "pullback", "buystop_wait": 1, "htf_lock": True, "alt_time": True, "channel_w2": True}),
        ("E13d_Combo_Bal_PlusPOR_BS3b", {"mode": "pullback_plus_por", "buystop_wait": 3, "htf_lock": True, "alt_time": True, "channel_w2": True}),
        ("E14a_HiConv_BS3b_Pure", {"mode": "pullback", "buystop_wait": 3, "htf_lock": True, "mansfield_rs": True, "rising_200": True, "alt_time": True, "channel_w2": True}),
        ("E14b_HiConv_BS1b_Pure", {"mode": "pullback", "buystop_wait": 1, "htf_lock": True, "mansfield_rs": True, "rising_200": True, "alt_time": True, "channel_w2": True}),
        ("E14c_HiConv_BS1b_PlusExit", {"mode": "pullback", "buystop_wait": 1, "htf_lock": True, "mansfield_rs": True, "rising_200": True, "alt_time": True, "channel_w2": True, "partial_15r_be": True}),
    ]

    report: dict[str, Any] = {
        "meta": {"set_a_tickers": len(set_a), "set_b_tickers": len(set_b)},
        "set_a": {},
        "set_b": {},
        "warnings_set_a": {},
        "warnings_set_b": {},
    }

    for tf in ("weekly", "daily"):
        ra: dict[str, Any] = {}
        rb: dict[str, Any] = {}
        print("\n" + "=" * 130)
        print(f"SET A ({len(set_a)} WATCHLIST) vs SET B ({len(set_b)} UNSEEN BROAD MARKET) — {tf.upper()} (2006-2026 ZERO-LOOKAHEAD)")
        print("=" * 130)
        for exp_id, spec in experiments:
            ra[exp_id] = _run_experiment(set_a, tf, spec)
            rb[exp_id] = _run_experiment(set_b, tf, spec)
            print(f"{exp_id:29s} | A: {_fmt_short(ra[exp_id]['all'])}")
            print(f"{'':29s} | B: {_fmt_short(rb[exp_id]['all'])}")

        print("-" * 130)
        print(f"SET B 10-BUCKET BREAKDOWN ({tf.upper()}): E0_Baseline vs E13a_Pure vs E13b_PlusExit vs E14b_HiConv")
        print("-" * 130)
        buckets = sorted(rb["E0_Baseline"]["by_group"].keys())
        for bname in buckets:
            print(f"[{bname}]")
            for key in ("E0_Baseline", "E13a_Combo_Bal_PureEntry", "E13b_Combo_Bal_PlusExit", "E14b_HiConv_BS1b_Pure"):
                st = rb[key]["by_group"].get(bname, {"n": 0})
                print(f"  {key:28s}: {_fmt_short(st)}")

        print("-" * 130)
        print(f"SET B DECADE ROBUSTNESS (2006-2016 vs 2017-2026) & BEAR STRESS ({tf.upper()})")
        print("-" * 130)
        for key in ("E0_Baseline", "E1_BuyStop_1b", "E2_BuyStop_3b", "E3_HTF_Lock", "E13a_Combo_Bal_PureEntry", "E13b_Combo_Bal_PlusExit", "E14b_HiConv_BS1b_Pure", "E14c_HiConv_BS1b_PlusExit"):
            print(f"[{key}]")
            print(f"  2006-2016   : {_fmt_short(rb[key]['is_2006_2016'])}")
            print(f"  2017-2026   : {_fmt_short(rb[key]['oos_2017_2026'])}")
            print(f"  Bear/Crash  : {_fmt_short(rb[key]['bear_crash'])}")
            print(f"  Bull/Other  : {_fmt_short(rb[key]['bull_other'])}")

        wa = _run_warnings_lab(set_a, tf)
        wb = _run_warnings_lab(set_b, tf)
        print("-" * 130)
        print(f"SET B E15 WARNINGS LAB ({tf.upper()})")
        print("-" * 130)
        for wid, wst in wb.items():
            print(
                f"  {wid:26s} | Total={wst['n']:4d} Acc={wst['acc_pct'] or 0:5.1f}% AvgDrop=-{wst['avg_max_drop'] or 0:4.1f}% | "
                f"W5={wst['w5_n']:4d} ({wst['w5_acc_pct'] or 0:5.1f}%) | WB={wst['wb_n']:4d} ({wst['wb_acc_pct'] or 0:5.1f}%)"
            )

        report["set_a"][tf] = ra
        report["set_b"][tf] = rb
        report["warnings_set_a"][tf] = wa
        report["warnings_set_b"][tf] = wb

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp_rep = REPORT_PATH.with_suffix(".json.tmp")
    tmp_rep.write_text(json.dumps(report, indent=2), encoding="utf-8")
    tmp_rep.replace(REPORT_PATH)
    print(f"\nFull benchmark report saved to {REPORT_PATH} (total time {time.time() - t0:.1f}s).")


if __name__ == "__main__":
    main()
