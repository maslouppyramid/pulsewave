"""Wave 2 Challenger Research Lab for PulseWave Package 1 (Round 2, Tracks 2 & 3).

Evaluates non-Echo Elliott Wave mechanisms and indicator principles strictly against
Set A (32) + Locked Dev Split (90), touching Locked Holdout Vault (89) ONLY when a
Challenger clears `check_dev_gate`. Never touches production `backend/packages/`.

Tracks covered:
  - Track 2: Structure, Pivots & NEoWave / Bill Williams Fractals (`R2_T2_01`..`10`)
  - Track 3: Momentum Oscillators (Miner DTosc, Williams AO) & Entry Scorecard Ablation (`R2_T3_01`..`14`)
  - Conditional Combo: Top Wave 2 Dev Passer + Top Wave 1 Runner Trail (`R2_W2_COMBO_Best_Plus_Trail`)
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
from backend.packages.pkg1_elliott_wave import (
    Pivot,
    fib_extension,
    fib_retrace_ratio,
    fib_retracement,
    should_use_log_scale,
    wave_magnitude,
)
from backend.research.challenger_lab import (
    CHAMPION_SPECS,
    _ensure_sidecars,
    _fmt_line,
    _load_tapes_split,
    _simulate_challenger_trade,
)
from backend.research.ew_benchmark_lab import (
    BENCH20Y_DIR,
    HIST20Y_DIR,
    TAPES_DIR,
    _discover_work_items,
    _era_for_date,
    _extract_wave_structure,
    _nanmax,
    _nanmin,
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
from backend.resample import compute_atr, compute_ema, compute_macd, compute_rsi, compute_sma, resample_ohlcv

WAVE2_SIDECARS_PATH = BENCH20Y_DIR / "_sidecars_wave2_v1.pkl"
W2_SCORECARD_BADGES = frozenset({"A+ Setup", "W2 Sweet Spot", "W2 Reversing", "W2 Coiling"})
W4_SCORECARD_BADGES = frozenset({"W4 Support Hold", "W4 Weak EWO", "Wave 4 Flag"})


# ---------------------------------------------------------------------------
# Causal Indicators (Zero Future Lookahead)
# ---------------------------------------------------------------------------

def _wilder_rsi_causal(closes: np.ndarray, period: int) -> np.ndarray:
    n = len(closes)
    out = np.full(n, np.nan, dtype=float)
    if n < period + 1:
        return out
    s = pd.Series(closes, dtype=float)
    delta = s.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean().to_numpy(dtype=float)
    avg_loss = loss.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean().to_numpy(dtype=float)
    valid = (~np.isnan(avg_gain)) & (~np.isnan(avg_loss))
    with np.errstate(divide="ignore", invalid="ignore"):
        rs = np.where(avg_loss > 1e-12, avg_gain / avg_loss, np.nan)
        rsi = 100.0 - (100.0 / (1.0 + rs))
        rsi = np.where(avg_loss <= 1e-12, np.where(avg_gain > 1e-12, 100.0, 50.0), rsi)
    out[valid] = rsi[valid]
    return out


def compute_dtosc(
    closes: np.ndarray,
    p_rsi: int = 13,
    p_stoch: int = 8,
    p_sk: int = 5,
    p_sd: int = 5,
) -> tuple[np.ndarray, np.ndarray]:
    """Robert Miner's causal Double Stochastic Oscillator (DTosc %SK, %SD)."""
    c = np.asarray(closes, dtype=float)
    n = len(c)
    if n == 0:
        return np.array([], dtype=float), np.array([], dtype=float)

    rsi = _wilder_rsi_causal(c, p_rsi)
    rsi_s = pd.Series(rsi, dtype=float)
    ll = rsi_s.rolling(p_stoch, min_periods=p_stoch).min().to_numpy(dtype=float)
    hh = rsi_s.rolling(p_stoch, min_periods=p_stoch).max().to_numpy(dtype=float)
    span = hh - ll

    raw = np.full(n, np.nan, dtype=float)
    valid = (~np.isnan(rsi)) & (~np.isnan(ll)) & (~np.isnan(hh))
    with np.errstate(divide="ignore", invalid="ignore"):
        raw[valid] = np.where(span[valid] > 1e-9, 100.0 * (rsi[valid] - ll[valid]) / span[valid], 50.0)

    sk = pd.Series(raw, dtype=float).rolling(p_sk, min_periods=p_sk).mean().to_numpy(dtype=float)
    sd = pd.Series(sk, dtype=float).rolling(p_sd, min_periods=p_sd).mean().to_numpy(dtype=float)
    return sk, sd


def compute_ao(highs: np.ndarray, lows: np.ndarray) -> dict[str, np.ndarray]:
    """Bill Williams Awesome Oscillator: SMA(mid, 5) - SMA(mid, 34) + causal patterns."""
    h = np.asarray(highs, dtype=float)
    lo = np.asarray(lows, dtype=float)
    n = len(h)
    mid = 0.5 * (h + lo)
    mid_s = pd.Series(mid, dtype=float)
    sma5 = mid_s.rolling(5, min_periods=5).mean().to_numpy(dtype=float)
    sma34 = mid_s.rolling(34, min_periods=34).mean().to_numpy(dtype=float)
    ao = sma5 - sma34
    ao_l = ao.tolist()

    ao_turn_up = np.zeros(n, dtype=bool)
    ao_saucer = np.zeros(n, dtype=bool)
    ao_zero_cross = np.zeros(n, dtype=bool)
    ao_twin_peaks = np.zeros(n, dtype=bool)

    isnan = math.isnan
    for t in range(1, n):
        at = ao_l[t]
        ap = ao_l[t - 1]
        if isnan(at) or isnan(ap):
            continue
        if at > ap:
            ao_turn_up[t] = True

        if t >= 2:
            app = ao_l[t - 2]
            if not isnan(app) and at > 0.0 and ap > 0.0 and app > 0.0 and app > ap and at > ap:
                ao_saucer[t] = True

        if at > 0.0:
            start_zc = t - 3 if t >= 3 else 0
            for k in range(start_zc, t):
                ak = ao_l[k]
                if not isnan(ak) and ak <= 0.0:
                    ao_zero_cross[t] = True
                    break

        if at < 0.0 and at > ap:
            w_start = t - 35 if t >= 36 else 1
            troughs: list[int] = []
            for k in range(w_start, t):
                akm = ao_l[k - 1]
                ak = ao_l[k]
                akp = ao_l[k + 1]
                if not (isnan(akm) or isnan(ak) or isnan(akp)) and ak < akm and ak <= akp:
                    troughs.append(k)
            if len(troughs) >= 2:
                p2 = troughs[-1]
                if ao_l[p2] < 0.0:
                    for p1 in reversed(troughs[:-1]):
                        if ao_l[p1] < 0.0 and ao_l[p2] > ao_l[p1]:
                            seg = ao_l[p1 : p2 + 1]
                            if not any(isnan(x) for x in seg) and max(seg) < 0.0:
                                ao_twin_peaks[t] = True
                                break

    ao_bull = ao_saucer | ao_zero_cross | ao_twin_peaks
    return {
        "ao": ao,
        "ao_turn_up": ao_turn_up,
        "ao_saucer": ao_saucer,
        "ao_zero_cross": ao_zero_cross,
        "ao_twin_peaks": ao_twin_peaks,
        "ao_bull": ao_bull,
    }


def compute_causal_fractals(
    highs: np.ndarray,
    lows: np.ndarray,
    closes: np.ndarray,
) -> dict[str, np.ndarray]:
    """Causal Bill Williams 5-bar fractals (center bar k confirmed ONLY at bar t = k + 2)."""
    h_l = np.asarray(highs, dtype=float).tolist()
    lo_l = np.asarray(lows, dtype=float).tolist()
    c_l = np.asarray(closes, dtype=float).tolist()
    n = len(c_l)

    up_frac = np.zeros(n, dtype=bool)
    dn_frac = np.zeros(n, dtype=bool)
    last_up_price = np.full(n, np.nan, dtype=float)
    last_dn_price = np.full(n, np.nan, dtype=float)
    bars_since_dn_frac = np.full(n, 999999, dtype=np.int32)
    fractal_bos_up = np.zeros(n, dtype=bool)

    cur_up = math.nan
    cur_dn = math.nan
    cur_dn_conf_idx = -1
    isnan = math.isnan

    for t in range(n):
        if t >= 4:
            k = t - 2
            hk = h_l[k]
            lk = lo_l[k]
            if hk > h_l[k - 2] and hk > h_l[k - 1] and hk >= h_l[k + 1] and hk > h_l[k + 2]:
                up_frac[t] = True
                cur_up = hk
            if lk < lo_l[k - 2] and lk < lo_l[k - 1] and lk <= lo_l[k + 1] and lk < lo_l[k + 2]:
                dn_frac[t] = True
                cur_dn = lk
                cur_dn_conf_idx = t
        last_up_price[t] = cur_up
        last_dn_price[t] = cur_dn
        if cur_dn_conf_idx >= 0:
            bars_since_dn_frac[t] = t - cur_dn_conf_idx
        if not isnan(cur_up) and c_l[t] > cur_up:
            fractal_bos_up[t] = True

    return {
        "up_frac_at_t_minus_2": up_frac,
        "dn_frac_at_t_minus_2": dn_frac,
        "last_up_price": last_up_price,
        "last_dn_frac_price": last_dn_price,
        "bars_since_dn_frac": bars_since_dn_frac,
        "fractal_bos_up": fractal_bos_up,
    }


def compute_echo_checks(
    opens: np.ndarray,
    highs: np.ndarray,
    lows: np.ndarray,
    closes: np.ndarray,
    vols: np.ndarray,
    rsi: np.ndarray,
    ema9: np.ndarray,
    ema21: np.ndarray,
    macd_line: np.ndarray,
    macd_sig: np.ndarray,
    sma50: np.ndarray,
    sma200: np.ndarray,
    *,
    zig_window: int | None = None,
    support_anchors: np.ndarray | None = None,
    eval_indices: list[int] | np.ndarray | None = None,
) -> dict[str, np.ndarray]:
    """Causal port of pkg1_elliott_wave.py's 5 Entry Reaction Scorecard checks."""
    o_l = np.asarray(opens, dtype=float).tolist()
    h_l = np.asarray(highs, dtype=float).tolist()
    lo_l = np.asarray(lows, dtype=float).tolist()
    c_l = np.asarray(closes, dtype=float).tolist()
    v_l = np.asarray(vols, dtype=float).tolist()
    r_l = np.asarray(rsi, dtype=float).tolist()
    e9_l = np.asarray(ema9, dtype=float).tolist()
    e21_l = np.asarray(ema21, dtype=float).tolist()
    ml_l = np.asarray(macd_line, dtype=float).tolist()
    ms_l = np.asarray(macd_sig, dtype=float).tolist()
    s50_l = np.asarray(sma50, dtype=float).tolist()
    s200_l = np.asarray(sma200, dtype=float).tolist()
    anc_l = np.asarray(support_anchors, dtype=float).tolist() if support_anchors is not None else None

    n = len(c_l)
    c1_candle = np.zeros(n, dtype=bool)
    c2_vol = np.zeros(n, dtype=bool)
    c3_rsi_div = np.zeros(n, dtype=bool)
    c4_mom = np.zeros(n, dtype=bool)
    c5_ma = np.zeros(n, dtype=bool)
    ma_failed_arr = np.zeros(n, dtype=bool)

    isnan = math.isnan
    indices = range(n) if eval_indices is None else eval_indices

    for t in indices:
        t = int(t)
        c_t = c_l[t]
        # 1. Bullish Candle (_detect_bullish_candle)
        if t >= 1:
            t_start = t - 3 if t >= 3 else 0
            for i in range(t_start + 1, t + 1):
                oi, hi, li, ci = o_l[i], h_l[i], lo_l[i], c_l[i]
                po, pc = o_l[i - 1], c_l[i - 1]
                rng = hi - li
                if rng < 1e-9:
                    rng = 1e-9
                body = abs(ci - oi)
                lower_wick = (oi if oi < ci else ci) - li
                upper_wick = hi - (oi if oi > ci else ci)
                if lower_wick >= max(body * 1.8, rng * 0.48) and upper_wick <= rng * 0.30 and ci >= li + rng * 0.55:
                    c1_candle[t] = True
                    break
                if pc < po and ci > oi and oi <= pc * 1.01 and ci >= po * 0.995:
                    c1_candle[t] = True
                    break
                if i == t and ci > oi and (ci - oi) / rng >= 0.58 and ci > pc * 1.015:
                    c1_candle[t] = True
                    break

        # 2. Volume Signature (_detect_volume_signature)
        if t >= 29:
            mean_base = sum(v_l[t - 29 : t - 4]) / 25.0
            avg20 = mean_base if mean_base > 0.0 else 1.0
            pullback_vol = sum(v_l[t - 17 : t - 3]) / 14.0
            recent_vol = max(v_l[t - 3 : t + 1])
            climax_vol = max(v_l[t - 9 : t])
            bouncing = c_t > min(c_l[t - 6 : t]) * 1.015
            if (pullback_vol < avg20 * 0.92 and recent_vol > avg20 * 1.25 and bouncing) or (
                climax_vol > avg20 * 1.85 and bouncing
            ):
                c2_vol[t] = True

        # 3. RSI(14) Bullish Divergence (_detect_rsi_bullish_divergence)
        w55_s = t - 54 if t >= 54 else 0
        sub_len = t + 1 - w55_s
        if sub_len >= 20:
            sub_lo = lo_l[w55_s : t + 1]
            sub_r = r_l[w55_s : t + 1]
            mid = sub_len // 2
            left_lo = sub_lo[:mid]
            right_lo = sub_lo[mid:]
            first_i = left_lo.index(min(left_lo))
            second_i = mid + right_lo.index(min(right_lo))
            if not (sub_lo[-1] < sub_lo[second_i] and sub_r[-1] < sub_r[second_i]):
                if (
                    sub_lo[second_i] <= sub_lo[first_i] * 1.015
                    and sub_r[second_i] > sub_r[first_i] + 2.0
                    and sub_r[first_i] <= 42.0
                ):
                    c3_rsi_div[t] = True

        # 4. Momentum / Short-Term MA Reclaim
        e9_t = e9_l[t]
        e21_t = e21_l[t]
        ema_reclaim = (not isnan(e9_t)) and (not isnan(e21_t)) and (c_t > e9_t) and (c_t > e21_t)
        ml_t = ml_l[t]
        ms_t = ms_l[t]
        macd_cross = False
        if not isnan(ml_t) and not isnan(ms_t) and ml_t > ms_t:
            if t >= 4:
                for k in range(2, 6):
                    idx_k = t + 1 - k
                    if idx_k >= 0 and (not isnan(ml_l[idx_k])) and (not isnan(ms_l[idx_k])) and ml_l[idx_k] <= ms_l[idx_k]:
                        macd_cross = True
                        break
            if not macd_cross and t >= 1 and (not isnan(ml_l[t - 1])) and ml_t > ml_l[t - 1]:
                macd_cross = True
        c4_mom[t] = ema_reclaim or macd_cross

        # 5. Major MA Reclaim / Break & Retest (_detect_ma_flip_or_reclaim)
        w0 = max(0, t + 1 - zig_window) if zig_window is not None else 0
        hist_len = t + 1 - w0
        if t - w0 >= 25:
            avg_v = sum(v_l[t - 24 : t]) / 24.0
        else:
            v_slice = v_l[w0 : t + 1]
            avg_v = max(sum(v_slice) / len(v_slice), 1.0)
        last_v = v_l[t]

        anchor = anc_l[t] if (anc_l is not None and not isnan(anc_l[t])) else c_t
        near_vals: list[float] = []
        ma_fail = False

        for ma_val in (s200_l[t], s50_l[t]):
            if isnan(ma_val) or ma_val <= 0.0:
                continue
            dist = (c_t - ma_val) / ma_val
            anchor_near = anchor > 0.0 and abs(anchor - ma_val) / ma_val <= 0.06
            if (-0.05 <= dist <= 0.08) or anchor_near:
                near_vals.append(ma_val)
            if -0.06 <= dist < -0.015 and last_v > avg_v * 1.25:
                ma_fail = True

        reclaimed = False
        if hist_len >= 25:
            t_tail_s = t - 24
            c_tail = c_l[t_tail_s : t + 1]
            l_tail = lo_l[t_tail_s : t + 1]
            v_tail = v_l[t_tail_s : t + 1]
            for ma_arr_l, min_req in ((s200_l, 200), (s50_l, 50)):
                if zig_window is not None and hist_len < min_req:
                    continue
                ma_tail = ma_arr_l[t_tail_s : t + 1]
                if zig_window is not None:
                    ma_tail = [
                        math.nan if ((hist_len - 25) + j_pos < min_req - 1) else ma_tail[j_pos]
                        for j_pos in range(25)
                    ]
                if isnan(ma_tail[-1]):
                    continue
                broke_above = any(
                    (not isnan(ma_tail[k]))
                    and (not isnan(ma_tail[k - 1]))
                    and c_tail[k] > ma_tail[k]
                    and c_tail[k - 1] <= ma_tail[k - 1]
                    for k in range(1, 18)
                )
                retested = any(
                    (not isnan(ma_tail[k]))
                    and ma_tail[k] > 0.0
                    and abs(l_tail[k] - ma_tail[k]) / ma_tail[k] <= 0.03
                    and v_tail[k] <= avg_v * 0.95
                    for k in range(12, 24)
                )
                holding = c_tail[-1] >= ma_tail[-1] * 0.995
                if broke_above and retested and holding:
                    reclaimed = True
                elif holding and c_tail[-1] > ma_tail[-1] and any(
                    (not isnan(ma_tail[k])) and c_tail[k] < ma_tail[k]
                    for k in range(15, 24)
                ):
                    reclaimed = True

        if not reclaimed and near_vals and not ma_fail:
            if c_t >= near_vals[0] * 0.99:
                reclaimed = True

        ma_failed_arr[t] = ma_fail
        c5_ma[t] = reclaimed and (not ma_fail)

    return {
        "c1_candle": c1_candle,
        "c2_vol": c2_vol,
        "c3_rsi_div": c3_rsi_div,
        "c4_mom": c4_mom,
        "c5_ma": c5_ma,
        "ma_failed": ma_failed_arr,
    }


# ---------------------------------------------------------------------------
# Fast Causal Pivot Detectors
# ---------------------------------------------------------------------------

def detect_zigzag_pivots_fast(
    highs: np.ndarray,
    lows: np.ndarray,
    closes: np.ndarray,
    atr14: np.ndarray,
    sensitivity: str = "medium",
    timeframe: str = "daily",
    dates: list[str] | None = None,
) -> list[Pivot]:
    """Pure-NumPy/Python-list mirror of pkg1_elliott_wave.detect_zigzag_pivots."""
    n = len(highs)
    if n < 15:
        return []

    date_list = dates if dates is not None else [str(i) for i in range(n)]
    valid = (~np.isnan(atr14)) & (closes > 0.0)
    if np.any(valid):
        ratios = atr14[valid] / closes[valid]
        atr_pct = float(np.median(ratios[-60:]))
    else:
        atr_pct = 0.03

    if timeframe == "weekly":
        base_map = {
            "tight": (0.11, 1.4, 0.26),
            "medium": (0.18, 2.2, 0.38),
            "wide": (0.28, 3.3, 0.54),
            "macro": (0.36, 4.2, 0.66),
        }
    else:
        base_map = {
            "tight": (0.07, 2.0, 0.20),
            "medium": (0.13, 3.3, 0.32),
            "wide": (0.22, 4.8, 0.48),
            "macro": (0.28, 6.0, 0.58),
        }
    min_pct, atr_mult, max_cap = base_map.get(sensitivity, base_map["medium"])
    threshold = min(max_cap, max(min_pct, atr_pct * atr_mult))

    h_l = highs.tolist()
    lo_l = lows.tolist()

    pivots: list[Pivot] = []
    trend = 0
    extreme_idx = 0
    extreme_high = h_l[0]
    extreme_low = lo_l[0]
    extreme_high_idx = 0
    extreme_low_idx = 0

    for i in range(1, n):
        h = h_l[i]
        lo = lo_l[i]
        if trend == 0:
            if h > extreme_high:
                extreme_high = h
                extreme_high_idx = i
            if lo < extreme_low:
                extreme_low = lo
                extreme_low_idx = i
            up_move = (h / extreme_low - 1.0) if extreme_low > 0 else 0.0
            down_move = (1.0 - lo / extreme_high) if extreme_high > 0 else 0.0
            if up_move >= threshold and up_move >= down_move:
                pivots.append(Pivot(extreme_low_idx, date_list[extreme_low_idx], extreme_low, "low"))
                trend = 1
                extreme_idx = i
                extreme_high = h
            elif down_move >= threshold:
                pivots.append(Pivot(extreme_high_idx, date_list[extreme_high_idx], extreme_high, "high"))
                trend = -1
                extreme_idx = i
                extreme_low = lo
        elif trend == 1:
            if h >= extreme_high:
                extreme_high = h
                extreme_idx = i
            elif extreme_high > 0 and (1.0 - lo / extreme_high) >= threshold:
                pivots.append(Pivot(extreme_idx, date_list[extreme_idx], extreme_high, "high"))
                trend = -1
                extreme_idx = i
                extreme_low = lo
        else:
            if lo <= extreme_low:
                extreme_low = lo
                extreme_idx = i
            elif extreme_low > 0 and (h / extreme_low - 1.0) >= threshold:
                pivots.append(Pivot(extreme_idx, date_list[extreme_idx], extreme_low, "low"))
                trend = 1
                extreme_idx = i
                extreme_high = h

    if trend == 1 and (not pivots or pivots[-1].idx != extreme_idx):
        pivots.append(Pivot(extreme_idx, date_list[extreme_idx], extreme_high, "high"))
    elif trend == -1 and (not pivots or pivots[-1].idx != extreme_idx):
        pivots.append(Pivot(extreme_idx, date_list[extreme_idx], extreme_low, "low"))

    if pivots:
        last = pivots[-1]
        end_i = n - 1
        if end_i > last.idx:
            if last.kind == "high" and lo_l[end_i] < last.price * (1.0 - threshold * 0.45):
                sub_slice = lo_l[last.idx :]
                sub_i = last.idx + sub_slice.index(min(sub_slice))
                if sub_i > last.idx:
                    pivots.append(Pivot(sub_i, date_list[sub_i], lo_l[sub_i], "low"))
            elif last.kind == "low" and h_l[end_i] > last.price * (1.0 + threshold * 0.45):
                sub_slice = h_l[last.idx :]
                sub_i = last.idx + sub_slice.index(max(sub_slice))
                if sub_i > last.idx:
                    pivots.append(Pivot(sub_i, date_list[sub_i], h_l[sub_i], "high"))
    elif n >= 2:
        min_i = lo_l.index(min(lo_l))
        max_i = h_l.index(max(h_l))
        if min_i < max_i:
            pivots = [
                Pivot(min_i, date_list[min_i], lo_l[min_i], "low"),
                Pivot(max_i, date_list[max_i], h_l[max_i], "high"),
            ]
        else:
            pivots = [
                Pivot(max_i, date_list[max_i], h_l[max_i], "high"),
                Pivot(min_i, date_list[min_i], lo_l[min_i], "low"),
            ]

    cleaned: list[Pivot] = []
    for p in pivots:
        if not cleaned:
            cleaned.append(p)
        elif cleaned[-1].kind == p.kind:
            if (p.kind == "high" and p.price >= cleaned[-1].price) or (
                p.kind == "low" and p.price <= cleaned[-1].price
            ):
                cleaned[-1] = p
        else:
            cleaned.append(p)
    return cleaned


def detect_local_atr_pivots(
    highs: np.ndarray,
    lows: np.ndarray,
    closes: np.ndarray,
    atr14: np.ndarray,
    atr_mult: float,
    min_pct_floor: float,
    dates: list[str] | None = None,
) -> list[Pivot]:
    """Strictly causal Local-ATR ZigZag using point-in-time ATR(14)[i] at every bar."""
    n = len(highs)
    if n < 15:
        return []

    date_list = dates if dates is not None else [str(i) for i in range(n)]
    h_l = highs.tolist()
    lo_l = lows.tolist()
    a_l = atr14.tolist()
    isnan = math.isnan

    pivots: list[Pivot] = []
    trend = 0
    extreme_idx = 0
    extreme_high = h_l[0]
    extreme_low = lo_l[0]
    extreme_high_idx = 0
    extreme_low_idx = 0

    for i in range(1, n):
        h = h_l[i]
        lo = lo_l[i]
        a_i = a_l[i]
        valid_atr = (not isnan(a_i)) and a_i > 0.0

        if trend == 0:
            if h > extreme_high:
                extreme_high = h
                extreme_high_idx = i
            if lo < extreme_low:
                extreme_low = lo
                extreme_low_idx = i
            rev_up = max(atr_mult * a_i, min_pct_floor * extreme_low) if valid_atr else (min_pct_floor * extreme_low)
            rev_dn = max(atr_mult * a_i, min_pct_floor * extreme_high) if valid_atr else (min_pct_floor * extreme_high)
            up_hit = (h - extreme_low) >= rev_up if rev_up > 0 else False
            dn_hit = (extreme_high - lo) >= rev_dn if rev_dn > 0 else False
            if up_hit and ((not dn_hit) or ((h / max(extreme_low, 1e-9) - 1.0) >= (1.0 - lo / max(extreme_high, 1e-9)))):
                pivots.append(Pivot(extreme_low_idx, date_list[extreme_low_idx], extreme_low, "low"))
                trend = 1
                extreme_idx = i
                extreme_high = h
            elif dn_hit:
                pivots.append(Pivot(extreme_high_idx, date_list[extreme_high_idx], extreme_high, "high"))
                trend = -1
                extreme_idx = i
                extreme_low = lo
        elif trend == 1:
            if h >= extreme_high:
                extreme_high = h
                extreme_idx = i
            else:
                rev_dn = max(atr_mult * a_i, min_pct_floor * extreme_high) if valid_atr else (min_pct_floor * extreme_high)
                if (extreme_high - lo) >= rev_dn:
                    pivots.append(Pivot(extreme_idx, date_list[extreme_idx], extreme_high, "high"))
                    trend = -1
                    extreme_idx = i
                    extreme_low = lo
        else:
            if lo <= extreme_low:
                extreme_low = lo
                extreme_idx = i
            else:
                rev_up = max(atr_mult * a_i, min_pct_floor * extreme_low) if valid_atr else (min_pct_floor * extreme_low)
                if (h - extreme_low) >= rev_up:
                    pivots.append(Pivot(extreme_idx, date_list[extreme_idx], extreme_low, "low"))
                    trend = 1
                    extreme_idx = i
                    extreme_high = h

    if trend == 1 and (not pivots or pivots[-1].idx != extreme_idx):
        pivots.append(Pivot(extreme_idx, date_list[extreme_idx], extreme_high, "high"))
    elif trend == -1 and (not pivots or pivots[-1].idx != extreme_idx):
        pivots.append(Pivot(extreme_idx, date_list[extreme_idx], extreme_low, "low"))

    if pivots:
        last = pivots[-1]
        end_i = n - 1
        if end_i > last.idx:
            a_end = a_l[end_i]
            valid_end = (not isnan(a_end)) and a_end > 0.0
            rev_end = max(atr_mult * a_end, min_pct_floor * last.price) if valid_end else (min_pct_floor * last.price)
            if last.kind == "high" and (last.price - lo_l[end_i]) >= 0.45 * rev_end:
                sub_slice = lo_l[last.idx :]
                sub_i = last.idx + sub_slice.index(min(sub_slice))
                if sub_i > last.idx:
                    pivots.append(Pivot(sub_i, date_list[sub_i], lo_l[sub_i], "low"))
            elif last.kind == "low" and (h_l[end_i] - last.price) >= 0.45 * rev_end:
                sub_slice = h_l[last.idx :]
                sub_i = last.idx + sub_slice.index(max(sub_slice))
                if sub_i > last.idx:
                    pivots.append(Pivot(sub_i, date_list[sub_i], h_l[sub_i], "high"))

    cleaned: list[Pivot] = []
    for p in pivots:
        if not cleaned:
            cleaned.append(p)
        elif cleaned[-1].kind == p.kind:
            if (p.kind == "high" and p.price >= cleaned[-1].price) or (
                p.kind == "low" and p.price <= cleaned[-1].price
            ):
                cleaned[-1] = p
        else:
            cleaned.append(p)
    _ = closes
    return cleaned


def detect_bw_fractal_pivots(
    highs: np.ndarray,
    lows: np.ndarray,
    atr14: np.ndarray,
    min_atr_mult: float = 1.5,
    dates: list[str] | None = None,
) -> list[Pivot]:
    """Causal 5-bar Bill Williams fractal pivots (k <= n - 3) pruned by ATR amplitude."""
    n = len(highs)
    if n < 15:
        return []

    date_list = dates if dates is not None else [str(i) for i in range(n)]
    h_l = highs.tolist()
    lo_l = lows.tolist()
    a_l = atr14.tolist()
    isnan = math.isnan

    raw: list[Pivot] = []
    for k in range(2, n - 2):
        hk = h_l[k]
        lk = lo_l[k]
        is_up = hk > h_l[k - 2] and hk > h_l[k - 1] and hk >= h_l[k + 1] and hk > h_l[k + 2]
        is_dn = lk < lo_l[k - 2] and lk < lo_l[k - 1] and lk <= lo_l[k + 1] and lk < lo_l[k + 2]
        if is_up and not is_dn:
            raw.append(Pivot(k, date_list[k], hk, "high"))
        elif is_dn and not is_up:
            raw.append(Pivot(k, date_list[k], lk, "low"))
        elif is_up and is_dn:
            if raw and raw[-1].kind == "low":
                raw.append(Pivot(k, date_list[k], hk, "high"))
            else:
                raw.append(Pivot(k, date_list[k], lk, "low"))

    def _collapse(pts: list[Pivot]) -> list[Pivot]:
        out: list[Pivot] = []
        for p in pts:
            if not out:
                out.append(p)
            elif out[-1].kind == p.kind:
                if (p.kind == "high" and p.price >= out[-1].price) or (p.kind == "low" and p.price <= out[-1].price):
                    out[-1] = p
            else:
                out.append(p)
        return out

    pivots = _collapse(raw)
    if min_atr_mult > 0.0 and len(pivots) >= 3:
        changed = True
        while changed and len(pivots) >= 3:
            changed = False
            kept: list[Pivot] = [pivots[0]]
            for p in pivots[1:]:
                prev = kept[-1]
                a_p = a_l[p.idx]
                min_amp = (min_atr_mult * a_p) if ((not isnan(a_p)) and a_p > 0.0) else (prev.price * 0.02)
                if abs(p.price - prev.price) >= min_amp:
                    kept.append(p)
                else:
                    changed = True
            pivots = _collapse(kept)

    if pivots:
        last = pivots[-1]
        a_end = a_l[-1]
        end_i = n - 1
        min_end = a_end if ((not isnan(a_end)) and a_end > 0.0) else (last.price * 0.02)
        if end_i > last.idx:
            if last.kind == "high" and (last.price - lo_l[end_i]) >= min_end:
                sub_slice = lo_l[last.idx :]
                sub_i = last.idx + sub_slice.index(min(sub_slice))
                if sub_i > last.idx:
                    pivots.append(Pivot(sub_i, date_list[sub_i], lo_l[sub_i], "low"))
            elif last.kind == "low" and (h_l[end_i] - last.price) >= min_end:
                sub_slice = h_l[last.idx :]
                sub_i = last.idx + sub_slice.index(max(sub_slice))
                if sub_i > last.idx:
                    pivots.append(Pivot(sub_i, date_list[sub_i], h_l[sub_i], "high"))

    return _collapse(pivots)


# ---------------------------------------------------------------------------
# Wave 2 Sidecar Cache Construction
# ---------------------------------------------------------------------------

def _build_wave2_sidecar_for_item(args: tuple[str, str]) -> tuple[str, dict[str, Any]]:
    sym, json_path_str = args
    rows = json.loads(Path(json_path_str).read_text(encoding="utf-8"))
    daily_df = _normalize_tiingo_rows(rows)
    weekly_df = resample_ohlcv(daily_df, "weekly")
    monthly_df = resample_ohlcv(daily_df, "monthly")
    tape = pickle.loads((TAPES_DIR / f"{sym}.pkl").read_bytes())

    w_dates = [idx.strftime("%Y-%m-%d") for idx in weekly_df.index]
    d_dates = [idx.strftime("%Y-%m-%d") for idx in daily_df.index]
    m_dates = [idx.strftime("%Y-%m-%d") for idx in monthly_df.index]

    if w_dates != tape["weekly"]["dates"] or d_dates != tape["daily"]["dates"]:
        raise ValueError(f"Date mismatch between OHLCV and tape for {sym}")

    w_sk13, w_sd13 = compute_dtosc(weekly_df["close"].to_numpy(dtype=float), 13, 8, 5, 5)
    m_sk13, m_sd13 = compute_dtosc(monthly_df["close"].to_numpy(dtype=float), 13, 8, 5, 5)

    out_sym: dict[str, Any] = {}
    for tf, df, tf_dates, zig_window in (
        ("weekly", weekly_df, w_dates, 180),
        ("daily", daily_df, d_dates, 360),
    ):
        opens = df["open"].to_numpy(dtype=float)
        highs = df["high"].to_numpy(dtype=float)
        lows = df["low"].to_numpy(dtype=float)
        closes = df["close"].to_numpy(dtype=float)
        vols = df["volume"].to_numpy(dtype=float)
        n = len(df)

        sk13, sd13 = (w_sk13, w_sd13) if tf == "weekly" else compute_dtosc(closes, 13, 8, 5, 5)
        sk8, sd8 = compute_dtosc(closes, 8, 5, 3, 3)

        # Causal HTF DTosc mapping: Daily <- completed Weekly, Weekly <- completed Monthly
        htf_dates_arr = m_dates if tf == "weekly" else w_dates
        htf_sk_src = m_sk13 if tf == "weekly" else w_sk13
        htf_sd_src = m_sd13 if tf == "weekly" else w_sd13
        htf_sk = np.full(n, np.nan, dtype=float)
        htf_sd = np.full(n, np.nan, dtype=float)
        htf_sk_prev = np.full(n, np.nan, dtype=float)
        for i, d_str in enumerate(tf_dates):
            pos = bisect.bisect_right(htf_dates_arr, d_str) - 1
            if pos >= 0:
                htf_sk[i] = htf_sk_src[pos]
                htf_sd[i] = htf_sd_src[pos]
                if pos >= 1:
                    htf_sk_prev[i] = htf_sk_src[pos - 1]

        ao_res = compute_ao(highs, lows)
        frac_res = compute_causal_fractals(highs, lows, closes)

        rsi14 = compute_rsi(df["close"], 14).to_numpy(dtype=float)
        ema9 = compute_ema(df["close"], 9).to_numpy(dtype=float)
        ema21 = compute_ema(df["close"], 21).to_numpy(dtype=float)
        macd_l_s, macd_s_s, _ = compute_macd(df["close"])
        macd_line = macd_l_s.to_numpy(dtype=float)
        macd_sig = macd_s_s.to_numpy(dtype=float)
        sma50 = compute_sma(df["close"], 50).to_numpy(dtype=float)
        sma200 = compute_sma(df["close"], 200).to_numpy(dtype=float)
        sma5 = compute_sma(df["close"], 5).to_numpy(dtype=float)
        sma35 = compute_sma(df["close"], 35).to_numpy(dtype=float)
        atr14 = compute_atr(df, 14).to_numpy(dtype=float)

        with np.errstate(divide="ignore", invalid="ignore"):
            ewo = np.where((~np.isnan(sma35)) & (np.abs(sma35) > 1e-9), (sma5 - sma35) / sma35 * 100.0, np.nan)

        # Extract NEoWave W4 structure & exact support_anchor for W2/W4 checkpoints on tape
        support_anchors = np.full(n, np.nan, dtype=float)
        neowave_w4: dict[int, dict[str, Any]] = {}
        block = tape.get(tf) or {}
        for cp in block.get("checkpoints", []):
            if cp["wave_phase"] not in ("wave_2", "wave_4"):
                continue
            t = int(cp["t"])
            w0 = max(0, t + 1 - zig_window)
            h_win = highs[w0 : t + 1]
            l_win = lows[w0 : t + 1]
            c_win = closes[w0 : t + 1]
            a_win = atr14[w0 : t + 1]
            d_win = tf_dates[w0 : t + 1]
            pivots = detect_zigzag_pivots_fast(h_win, l_win, c_win, a_win, "medium", tf, d_win)
            bwc, p0, p1, p2, p3, p4, _, _ = _extract_wave_structure(pivots, float(closes[t]), tf)

            r_lo = float(l_win[-180:].min())
            r_hi = float(h_win[-180:].max())
            use_log = should_use_log_scale(tf, r_lo, r_hi)
            if bwc == 2 and p0 and p1 and p2:
                use_log = should_use_log_scale(tf, p0.price, p1.price)
                support_anchors[t] = round(float(fib_retracement(p0.price, p1.price, 0.618, use_log)), 2)
            elif bwc == 4 and p0 and p1 and p2 and p3 and p4:
                support_anchors[t] = round(float(fib_retracement(p2.price, p3.price, 0.50, use_log)), 2)
                t1 = max(1, p1.idx - p0.idx)
                t3 = max(1, p3.idx - p2.idx)
                vel1 = wave_magnitude(p0.price, p1.price, use_log) / float(t1)
                vel3 = wave_magnitude(p2.price, p3.price, use_log) / float(t3)
                w3_vel_ok = bool(vel3 >= vel1)

                end_local = (t + 1 - w0) - 1
                p0_global_idx = w0 + p0.idx
                p0_price = float(p0.price)
                above_02_tl = True
                proj_02_at_t = 0.0
                slope_02 = 0.0
                if p2.idx > p0.idx and p0.price > 0.0 and p2.price > 0.0:
                    slope_02 = (math.log(float(p2.price)) - math.log(p0_price)) / float(p2.idx - p0.idx)
                    proj_02_at_t = p0_price * math.exp(slope_02 * float(end_local - p0.idx))
                    above_02_tl = bool(closes[t] >= proj_02_at_t)
                neowave_w4[t] = {
                    "w3_vel_ok": w3_vel_ok,
                    "above_02_tl": above_02_tl,
                    "proj_02_at_t": proj_02_at_t,
                    "p0_global_idx": p0_global_idx,
                    "p0_price": p0_price,
                    "slope_02": slope_02,
                }

        cp_indices = [int(cp["t"]) for cp in block.get("checkpoints", [])]
        echo = compute_echo_checks(
            opens, highs, lows, closes, vols,
            rsi14, ema9, ema21, macd_line, macd_sig, sma50, sma200,
            zig_window=zig_window,
            support_anchors=support_anchors,
            eval_indices=cp_indices,
        )

        out_sym[tf] = {
            "dtosc13_sk": sk13,
            "dtosc13_sd": sd13,
            "dtosc8_sk": sk8,
            "dtosc8_sd": sd8,
            "htf_dtosc13_sk": htf_sk,
            "htf_dtosc13_sd": htf_sd,
            "htf_dtosc13_sk_prev": htf_sk_prev,
            "ao": ao_res["ao"],
            "ao_turn_up": ao_res["ao_turn_up"],
            "ao_bull": ao_res["ao_bull"],
            "bars_since_dn_frac": frac_res["bars_since_dn_frac"],
            "last_dn_frac_price": frac_res["last_dn_frac_price"],
            "fractal_bos_up": frac_res["fractal_bos_up"],
            "c1_candle": echo["c1_candle"],
            "c2_vol": echo["c2_vol"],
            "c3_rsi_div": echo["c3_rsi_div"],
            "c4_mom": echo["c4_mom"],
            "c5_ma": echo["c5_ma"],
            "ma_failed": echo["ma_failed"],
            "ewo": ewo,
            "sma50": sma50,
            "sma200": sma200,
            "neowave_w4": neowave_w4,
        }

    return sym, out_sym


def _ensure_wave2_sidecars(items: list[tuple[str, str, str, Path]], force_rebuild: bool = False) -> dict[str, Any]:
    if WAVE2_SIDECARS_PATH.exists() and not force_rebuild:
        bundle = pickle.loads(WAVE2_SIDECARS_PATH.read_bytes())
        expected = {sym for sym, _, _, _ in items}
        if bundle.get("version") == "w2_v1" and expected.issubset(bundle.get("tickers", {}).keys()):
            return bundle

    t0 = time.time()
    print(f"Building Wave 2 causal sidecars for {len(items)} tickers -> {WAVE2_SIDECARS_PATH}...")
    work = [(sym, str(jpath)) for sym, _, _, jpath in items]
    workers = min(len(work), os.cpu_count() or 2)
    tickers_w2: dict[str, Any] = {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(_build_wave2_sidecar_for_item, w) for w in work]
        for fut in as_completed(futs):
            sym, data = fut.result()
            tickers_w2[sym] = data

    bundle = {"version": "w2_v1", "tickers": tickers_w2}
    tmp = WAVE2_SIDECARS_PATH.with_suffix(".pkl.tmp")
    tmp.write_bytes(pickle.dumps(bundle, protocol=pickle.HIGHEST_PROTOCOL))
    tmp.replace(WAVE2_SIDECARS_PATH)
    print(f"Wave 2 sidecars ready in {time.time() - t0:.1f}s.")
    return bundle


# ---------------------------------------------------------------------------
# Trade Simulator & Evaluators
# ---------------------------------------------------------------------------

def _simulate_trade_wave2(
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
    partial_15r_be: bool = True,
    partial_frac: float = 0.33,
    partial_r: float = 1.5,
    runner_trail: str | None = None,
    uncap_3r: bool = False,
    ignore_fib_target_on_runner: bool = False,
    tl_stop_params: tuple[int, float, float] | None = None,
) -> dict[str, Any] | None:
    """Delegate to _simulate_challenger_trade unless W4 NEoWave 0-2 TL early close stop is active."""
    if tl_stop_params is None:
        return _simulate_challenger_trade(
            opens=opens,
            highs=highs,
            lows=lows,
            closes=closes,
            dates=dates,
            t=t,
            inv_price=inv_price,
            tgt_price=tgt_price,
            long_horizon=long_horizon,
            atr14=atr14,
            ema20=ema20,
            buystop_wait=buystop_wait,
            trigger_price=trigger_price,
            partial_15r_be=partial_15r_be,
            partial_frac=partial_frac,
            partial_r=partial_r,
            runner_trail=runner_trail,
            uncap_3r=uncap_3r,
            ignore_fib_target_on_runner=ignore_fib_target_on_runner,
        )

    n = len(closes)
    if t + 1 >= n:
        return None
    eff_inv = float(inv_price)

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

    peak_high = entry_price
    trail_peak = entry_price
    trough_low = entry_price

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
    p0_gidx, p0_price, slope_02 = tl_stop_params

    for j in range(entry_idx, max_exit_idx + 1):
        if highs[j] > peak_high:
            peak_high = float(highs[j])
        if lows[j] < trough_low:
            trough_low = float(lows[j])

        if scaled:
            if runner_trail in ("atr25", "atr30"):
                prev_atr = float(atr14[j - 1]) if (atr14 is not None and j > 0 and not np.isnan(atr14[j - 1])) else math.nan
                trail_stop = max(entry_price, trail_peak - atr_mult * prev_atr) if not math.isnan(prev_atr) else entry_price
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
            proj_tl_j = p0_price * math.exp(slope_02 * float(j - p0_gidx))
            eff_stop = max(eff_inv, proj_tl_j) if proj_tl_j > eff_inv else eff_inv
            if closes[j] < eff_stop:
                c_j = float(closes[j])
                realized_ret = (c_j / entry_price - 1.0) * 100.0
                realized_r = (c_j - entry_price) / max(risk, 1e-9)
                exit_idx = j
                outcome = "0-2 TL Stop" if (proj_tl_j > eff_inv and c_j >= eff_inv) else "Invalidated (Close)"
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

        if highs[j] > trail_peak:
            trail_peak = float(highs[j])

    if rem > 0.0:
        c_end = float(closes[max_exit_idx])
        realized_ret += rem * (c_end / entry_price - 1.0) * 100.0
        realized_r += rem * ((c_end - entry_price) / max(risk, 1e-9))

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
        "return_pct": round(realized_ret, 2),
        "r_multiple": round(realized_r, 3),
        "mfe_pct": round(mfe_pct, 1),
        "mae_pct": round(mae_pct, 1),
        "outcome": outcome,
        "won": realized_ret > 0.0,
    }


def _scorecard_ok(w2_sc: dict[str, Any], t: int, scorecard_mode: str) -> bool:
    c1 = bool(w2_sc["c1_candle"][t])
    c2 = bool(w2_sc["c2_vol"][t])
    c3 = bool(w2_sc["c3_rsi_div"][t])
    c4 = bool(w2_sc["c4_mom"][t])
    c5 = bool(w2_sc["c5_ma"][t])

    sk13 = w2_sc["dtosc13_sk"][t]
    sd13 = w2_sc["dtosc13_sd"][t]
    sk13_prev = w2_sc["dtosc13_sk"][t - 1] if t >= 1 else math.nan
    dtosc_bull = (
        (not np.isnan(sk13))
        and (not np.isnan(sd13))
        and (not np.isnan(sk13_prev))
        and (sk13 > sd13)
        and (sk13 >= sk13_prev)
        and (sk13 < 75.0)
    )
    ao_bt = bool(w2_sc["ao_bull"][t] or w2_sc["ao_turn_up"][t]) if not np.isnan(w2_sc["ao"][t]) else False

    if scorecard_mode == "baseline_5check":
        return (int(c1) + int(c2) + int(c3) + int(c4) + int(c5)) >= 2
    if scorecard_mode == "no_candle":
        return (int(c2) + int(c3) + int(c4) + int(c5)) >= 2
    if scorecard_mode == "no_vol_sig":
        return (int(c1) + int(c3) + int(c4) + int(c5)) >= 2
    if scorecard_mode == "no_rsi_div":
        return (int(c1) + int(c2) + int(c4) + int(c5)) >= 2
    if scorecard_mode == "no_mom_reclaim":
        return (int(c1) + int(c2) + int(c3) + int(c5)) >= 2
    if scorecard_mode == "no_ma_reclaim":
        return (int(c1) + int(c2) + int(c3) + int(c4)) >= 2
    if scorecard_mode == "ge3":
        return (int(c1) + int(c2) + int(c3) + int(c4) + int(c5)) >= 3
    if scorecard_mode == "replace_rsi_dtosc":
        return (int(c1) + int(c2) + int(dtosc_bull) + int(c4) + int(c5)) >= 2
    if scorecard_mode == "replace_vol_ao":
        return (int(c1) + int(ao_bt) + int(c3) + int(c4) + int(c5)) >= 2
    if scorecard_mode == "7check_ge3":
        return (int(c1) + int(c2) + int(c3) + int(c4) + int(c5) + int(dtosc_bull) + int(ao_bt)) >= 3
    raise ValueError(f"Unknown scorecard_mode: {scorecard_mode!r}")


def _evaluate_wave2_tape_spec(
    tapes: dict[str, dict[str, Any]],
    sidecars_v1: dict[str, Any],
    sidecars_w2: dict[str, Any],
    tf: str,
    spec: dict[str, Any],
) -> dict[str, Any]:
    is_weekly = tf == "weekly"
    long_horizon = 26 if is_weekly else 60
    cooldown = 2 if is_weekly else 6

    sc1_tickers = sidecars_v1["tickers"]
    sc2_tickers = sidecars_w2["tickers"]
    scorecard_mode = spec.get("scorecard_mode")
    mode = spec.get("mode", "pullback")

    trades: list[dict[str, Any]] = []
    for sym, tdata in sorted(tapes.items()):
        block = tdata.get(tf)
        if not block:
            continue
        sc1 = sc1_tickers[sym][tf]
        sc2 = sc2_tickers[sym][tf]

        opens = block["opens"]
        highs = block["highs"]
        lows = block["lows"]
        closes = block["closes"]
        dates = block["dates"]
        checkpoints = block["checkpoints"]

        atr14 = sc1["atr14"]
        ema20 = sc1["ema20"]
        sk13_arr = sc2["dtosc13_sk"]
        sd13_arr = sc2["dtosc13_sd"]
        sk8_arr = sc2["dtosc8_sk"]
        sd8_arr = sc2["dtosc8_sd"]
        htf_sk_arr = sc2["htf_dtosc13_sk"]
        htf_sd_arr = sc2["htf_dtosc13_sd"]
        htf_sk_prev_arr = sc2["htf_dtosc13_sk_prev"]
        ao_arr = sc2["ao"]
        ao_turn_arr = sc2["ao_turn_up"]
        ao_bull_arr = sc2["ao_bull"]
        bars_dn_arr = sc2["bars_since_dn_frac"]
        dn_price_arr = sc2["last_dn_frac_price"]
        bos_up_arr = sc2["fractal_bos_up"]
        nw4_map = sc2["neowave_w4"]

        next_allowed = 0
        for cp in checkpoints:
            t = cp["t"]
            if t < next_allowed:
                continue

            badge = cp["badge"]
            inv = cp["inv"]
            tgt = cp["tgt"]
            is_pullback_hit = False

            if scorecard_mode is not None:
                wp = cp["wave_phase"]
                if (wp == "wave_2" and badge in W2_SCORECARD_BADGES) or (
                    wp == "wave_4" and badge in W4_SCORECARD_BADGES
                ):
                    if _scorecard_ok(sc2, t, scorecard_mode):
                        eff_badge = "W4 Support Hold" if wp == "wave_4" else (badge if badge != "W2 Coiling" else "W2 Reversing")
                        if not (
                            spec.get("ewo_struct")
                            and eff_badge == "W4 Support Hold"
                            and not (cp["ewo_w3_peak_ok"] and cp["ewo_w4_reset_ok"])
                        ):
                            badge = eff_badge
                            is_pullback_hit = True
            else:
                if cp["status"] == "bullish" and badge in LONG_BADGES:
                    if not (
                        spec.get("ewo_struct")
                        and badge == "W4 Support Hold"
                        and not (cp["ewo_w3_peak_ok"] and cp["ewo_w4_reset_ok"])
                    ):
                        is_pullback_hit = True

            if not is_pullback_hit:
                if mode == "pullback_plus_por" and cp["w3_por"]:
                    badge = "W3 Breakout"
                    inv = cp["por_inv"]
                    tgt = cp["por_target"]
                else:
                    continue

            if inv is None or tgt is None:
                continue

            # Track 2 filters
            nw_info = nw4_map.get(t) if badge == "W4 Support Hold" else None
            if spec.get("nw_w3_vel") and nw_info is not None and not nw_info["w3_vel_ok"]:
                continue
            if spec.get("nw_02_tl_hold") and nw_info is not None and not nw_info["above_02_tl"]:
                continue

            if spec.get("bw_fractal_turn"):
                max_age = 6 if is_weekly else 10
                dn_p = dn_price_arr[t]
                if int(bars_dn_arr[t]) > max_age or np.isnan(dn_p) or float(closes[t]) <= float(dn_p):
                    continue

            if spec.get("bw_fractal_bos") and not bool(bos_up_arr[t]):
                continue

            # Track 3 oscillator filters
            if spec.get("dtosc_cross") or spec.get("dtosc_dual_tf"):
                sk = sk13_arr[t]
                sd = sd13_arr[t]
                sk_prev = sk13_arr[t - 1] if t >= 1 else math.nan
                if not (np.isnan(sk) or np.isnan(sd) or np.isnan(sk_prev)):
                    if not (sk > sd and sk >= sk_prev and sk < 75.0):
                        continue
                if spec.get("dtosc_dual_tf"):
                    h_sk = htf_sk_arr[t]
                    h_sd = htf_sd_arr[t]
                    h_prev = htf_sk_prev_arr[t]
                    if not (np.isnan(h_sk) or np.isnan(h_sd)):
                        htf_ok = (h_sk > h_sd) or (
                            h_sk < 30.0 and (not np.isnan(h_prev)) and (h_sk > h_prev)
                        )
                        if not htf_ok:
                            continue

            if spec.get("dtosc_os_turn"):
                sk8 = sk8_arr[t]
                sd8 = sd8_arr[t]
                if not (np.isnan(sk8) or np.isnan(sd8)):
                    os_seg = sk8_arr[max(0, t - 4) : t + 1]
                    if np.all(np.isnan(os_seg)):
                        min_os = 50.0
                    else:
                        min_os = float(np.nanmin(os_seg))
                    if not (sk8 > sd8 and min_os <= 35.0):
                        continue

            if spec.get("ao_strict"):
                if not np.isnan(ao_arr[t]) and not bool(ao_bull_arr[t]):
                    continue
            elif spec.get("ao_bull_or_turn"):
                if not np.isnan(ao_arr[t]) and not (bool(ao_bull_arr[t]) or bool(ao_turn_arr[t])):
                    continue

            tl_stop_params: tuple[int, float, float] | None = None
            if spec.get("nw_02_early_stop") and nw_info is not None and abs(nw_info["slope_02"]) > 0.0:
                tl_stop_params = (nw_info["p0_global_idx"], nw_info["p0_price"], nw_info["slope_02"])

            tr = _simulate_trade_wave2(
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
                partial_frac=float(spec.get("partial_frac", 0.33)),
                partial_r=float(spec.get("partial_r", 1.5)),
                runner_trail=spec.get("runner_trail"),
                uncap_3r=bool(spec.get("uncap_3r", False)),
                ignore_fib_target_on_runner=bool(spec.get("ignore_fib_target_on_runner", False)),
                tl_stop_params=tl_stop_params,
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
# Alternative Pivot Engine Evaluator (Parallel Across Tickers)
# ---------------------------------------------------------------------------

def _eval_ticker_alt_pivot(args: tuple[str, dict[str, Any], dict[str, Any], dict[str, Any], str, dict[str, Any]]) -> list[dict[str, Any]]:
    sym, block, sc1, sc2, tf, spec = args
    is_weekly = tf == "weekly"
    long_horizon = 26 if is_weekly else 60
    cooldown = 2 if is_weekly else 6
    zig_window = 180 if is_weekly else 360
    step = 1 if is_weekly else 5

    opens = block["opens"]
    highs = block["highs"]
    lows = block["lows"]
    closes = block["closes"]
    dates = block["dates"]
    checkpoints = block["checkpoints"]

    atr14 = sc1["atr14"]
    ema20 = sc1["ema20"]
    vols = block.get("volumes")
    # Derive volume proxy cleanly? Wait: tapes don't store volumes, compute vol checks via sc2 + raw check:
    c1_arr = sc2["c1_candle"]
    c2_arr = sc2["c2_vol"]
    c3_arr = sc2["c3_rsi_div"]
    c4_arr = sc2["c4_mom"]
    c5_arr = sc2["c5_ma"]
    ma_fail_arr = sc2["ma_failed"]
    ewo_arr = sc2["ewo"]
    sma50_arr = sc2["sma50"]
    sma200_arr = sc2["sma200"]

    pivot_engine = spec["pivot_engine"]
    atr_mult = float(spec.get("atr_mult", 3.0))
    min_pct_floor = float(spec.get("min_pct_floor", 0.04))
    min_atr_mult = float(spec.get("min_atr_mult", 1.5))
    mode = spec.get("mode", "pullback")
    ewo_struct = bool(spec.get("ewo_struct", False))

    trades: list[dict[str, Any]] = []
    next_allowed = 0

    for cp in checkpoints:
        t = int(cp["t"])
        if t < next_allowed:
            continue

        w0 = max(0, t + 1 - zig_window)
        h_win = highs[w0 : t + 1]
        l_win = lows[w0 : t + 1]
        c_win = closes[w0 : t + 1]
        a_win = atr14[w0 : t + 1]
        d_win = dates[w0 : t + 1]
        hist_len = t + 1 - w0
        end_local = hist_len - 1
        c_t = float(closes[t])

        if pivot_engine == "baseline_medium":
            pivots = detect_zigzag_pivots_fast(h_win, l_win, c_win, a_win, "medium", tf, d_win)
        elif pivot_engine == "zigzag_tight":
            pivots = detect_zigzag_pivots_fast(h_win, l_win, c_win, a_win, "tight", tf, d_win)
        elif pivot_engine == "local_atr":
            pivots = detect_local_atr_pivots(h_win, l_win, c_win, a_win, atr_mult, min_pct_floor, d_win)
        elif pivot_engine == "bw_fractals":
            pivots = detect_bw_fractal_pivots(h_win, l_win, a_win, min_atr_mult, d_win)
        else:
            raise ValueError(f"Unknown pivot_engine: {pivot_engine!r}")

        if len(pivots) < 2:
            continue

        bwc, p0, p1, p2, p3, p4, _, _ = _extract_wave_structure(pivots, c_t, tf)
        r_lo = float(l_win[-180:].min())
        r_hi = float(h_win[-180:].max())
        use_log = should_use_log_scale(tf, r_lo, r_hi)
        if bwc == 2 and p0 and p1 and p2:
            use_log = should_use_log_scale(tf, p0.price, p1.price)

        below_50 = bool((not np.isnan(sma50_arr[t])) and c_t < sma50_arr[t])
        below_200 = bool((not np.isnan(sma200_arr[t])) and c_t < sma200_arr[t])
        confirmed_downtrend = below_200 and below_50
        w2_trend_blocked = confirmed_downtrend
        w4_trend_blocked = confirmed_downtrend if is_weekly else below_200

        ma_failed = bool(ma_fail_arr[t])
        entry_score = int(c1_arr[t]) + int(c2_arr[t]) + int(c3_arr[t]) + int(c4_arr[t]) + int(c5_arr[t])

        badge: str | None = None
        inv: float | None = None
        tgt: float | None = None

        if bwc == 2 and p0 and p1 and p2:
            w2_retrace = fib_retrace_ratio(p0.price, p1.price, p2.price, use_log)
            min_w2_close = float(np.min(c_win[p1.idx :])) if p1.idx < hist_len else p2.price
            w2_rule_ok = min_w2_close >= p0.price
            deep_w2_warning = (w2_retrace >= 0.85) and w2_rule_ok
            if (not deep_w2_warning) and w2_rule_ok and (not ma_failed) and (not w2_trend_blocked) and entry_score >= 2:
                in_w2_sweet = 0.58 <= w2_retrace <= 0.82
                badge = "W2 Sweet Spot" if in_w2_sweet else "W2 Reversing"
                inv = round(float(p0.price), 2)
                tgt = round(float(fib_extension(p0.price, p1.price, p2.price, 1.272, use_log)), 2)

        elif bwc == 4 and p0 and p1 and p2 and p3 and p4:
            w4_close_min = float(np.min(c_win[p3.idx :])) if p3.idx < hist_len else p4.price
            w4_rule_ok = w4_close_min >= p1.price
            if w4_rule_ok and (not w4_trend_blocked) and entry_score >= 2:
                ewo_ok = True
                if ewo_struct:
                    e_win = ewo_arr[w0 : t + 1]
                    w1_ewo = _nanmax(e_win[p0.idx : p1.idx + 1])
                    w3_ewo = _nanmax(e_win[p2.idx : p3.idx + 1])
                    if w1_ewo is not None and w3_ewo is not None and w3_ewo <= w1_ewo:
                        ewo_ok = False
                    if ewo_ok and w3_ewo is not None:
                        w4_ewo_min = _nanmin(e_win[p3.idx : end_local + 1])
                        if w4_ewo_min is not None and w4_ewo_min > max(0.0, 0.35 * w3_ewo):
                            ewo_ok = False
                if ewo_ok:
                    badge = "W4 Support Hold"
                    inv = round(float(p1.price), 2)
                    tgt = round(float(fib_extension(p0.price, p3.price, p4.price, 0.618, use_log)), 2)

        if badge is None and mode == "pullback_plus_por" and bwc in (2, 3) and p0 and p1 and p2:
            fresh_w3 = (bwc == 2) or (p3 is not None and (end_local - p3.idx) <= (2 if is_weekly else 6))
            w2_retrace = fib_retrace_ratio(p0.price, p1.price, p2.price, use_log)
            if (
                fresh_w3
                and p2.price > p0.price
                and 0.25 <= w2_retrace <= 0.82
                and float(np.min(c_win[p1.idx :])) >= p0.price
                and c_t > p1.price
                and c_t <= p1.price * 1.12
                and float(closes[max(0, t - step)]) <= p1.price * 1.01
                and (float(cp["vol_ratio"]) >= 1.20 or float(cp["vol3_max_ratio"]) >= 1.25)
                and not confirmed_downtrend
            ):
                badge = "W3 Breakout"
                inv = round(float(p2.price), 2)
                tgt = round(float(fib_extension(p0.price, p1.price, p2.price, 1.618, use_log)), 2)

        if badge is None or inv is None or tgt is None:
            continue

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
            trigger_price=float(highs[t]),
            partial_15r_be=bool(spec.get("partial_15r_be", True)),
            partial_frac=float(spec.get("partial_frac", 0.33)),
            partial_r=float(spec.get("partial_r", 1.5)),
            runner_trail=spec.get("runner_trail"),
            uncap_3r=bool(spec.get("uncap_3r", False)),
            ignore_fib_target_on_runner=bool(spec.get("ignore_fib_target_on_runner", False)),
        )
        if tr is None:
            continue

        tr["ticker"] = sym
        tr["signal_date"] = dates[t]
        tr["badge"] = badge
        tr["era"] = _era_for_date(dates[t])
        trades.append(tr)
        next_allowed = tr["exit_idx"] + cooldown

    _ = vols
    return trades


def _evaluate_alt_pivot_engine(
    pool: ProcessPoolExecutor,
    tapes: dict[str, dict[str, Any]],
    sidecars_v1: dict[str, Any],
    sidecars_w2: dict[str, Any],
    tf: str,
    spec: dict[str, Any],
) -> dict[str, Any]:
    sc1_tickers = sidecars_v1["tickers"]
    sc2_tickers = sidecars_w2["tickers"]
    tasks = []
    for sym, tdata in sorted(tapes.items()):
        block = tdata.get(tf)
        if not block:
            continue
        tasks.append((sym, block, sc1_tickers[sym][tf], sc2_tickers[sym][tf], tf, spec))

    all_trades: list[dict[str, Any]] = []
    group_map = {sym: tdata["group"] for sym, tdata in tapes.items()}
    for t_list in pool.map(_eval_ticker_alt_pivot, tasks, chunksize=8):
        for tr in t_list:
            tr["group"] = group_map.get(tr["ticker"], "")
            all_trades.append(tr)

    is_trades = [tr for tr in all_trades if tr["signal_date"] <= "2016-12-31"]
    oos_trades = [tr for tr in all_trades if tr["signal_date"] >= "2017-01-01"]
    bear_trades = [
        tr for tr in all_trades if tr["era"] in ("2007-2009 (GFC Bear)", "2021-2022 (Rate-Hike Bear)")
    ]
    return {
        "all": _summarize_trades(all_trades),
        "is_2006_2016": _summarize_trades(is_trades),
        "oos_2017_2026": _summarize_trades(oos_trades),
        "bear_crash": _summarize_trades(bear_trades),
    }


# ---------------------------------------------------------------------------
# Wave 2 Challengers Catalog
# ---------------------------------------------------------------------------

def _wave2_challengers(tf: str, base_spec: dict[str, Any]) -> list[tuple[str, str, str, dict[str, Any]]]:
    is_weekly = tf == "weekly"

    def _m(**overrides: Any) -> dict[str, Any]:
        d = dict(base_spec)
        d.update(overrides)
        return d

    return [
        # Track 2: Structure, Pivots & NEoWave / Fractals
        ("R2_T2_01_NEoWave_W3_Velocity", "Track 2 · Wave/Pivots", "On W4 Setups require Wave 3 price/bar velocity >= Wave 1 velocity", _m(nw_w3_vel=True)),
        ("R2_T2_02_NEoWave_02_TL_Hold", "Track 2 · Wave/Pivots", "On W4 Setups require close above NEoWave 0-2 semi-log trendline", _m(nw_02_tl_hold=True)),
        ("R2_T2_03_NEoWave_02_Early_Stop", "Track 2 · Wave/Pivots", "On W4 Setups trail close stop along max(W1 Top, NEoWave 0-2 TL) before +1.5R", _m(nw_02_early_stop=True)),
        ("R2_T2_04_BW_Fractal_Turn", "Track 2 · Wave/Pivots", "Require causal 5-bar down-fractal within 6w/10d & close > fractal low", _m(bw_fractal_turn=True)),
        ("R2_T2_05_BW_Fractal_BOS", "Track 2 · Wave/Pivots", "Require close above latest confirmed 5-bar up-fractal (Break of Structure)", _m(bw_fractal_bos=True)),
        ("R2_T2_06_Pivot_LocalATR_30", "Track 2 · Wave/Pivots", "Causal Local-ATR ZigZag pivots (3.0x ATR[i], floor 4% W / 3% D)", _m(pivot_engine="local_atr", atr_mult=3.0, min_pct_floor=(0.04 if is_weekly else 0.03))),
        ("R2_T2_07_Pivot_LocalATR_40", "Track 2 · Wave/Pivots", "Causal Local-ATR ZigZag pivots (4.0x ATR[i], floor 5% W / 3.5% D)", _m(pivot_engine="local_atr", atr_mult=4.0, min_pct_floor=(0.05 if is_weekly else 0.035))),
        ("R2_T2_08_Pivot_LocalATR_50", "Track 2 · Wave/Pivots", "Causal Local-ATR ZigZag pivots (5.0x ATR[i], floor 6% W / 4% D)", _m(pivot_engine="local_atr", atr_mult=5.0, min_pct_floor=(0.06 if is_weekly else 0.04))),
        ("R2_T2_09_Pivot_BW_Fractals", "Track 2 · Wave/Pivots", "Causal 5-bar Bill Williams fractal pivots pruned to >= 1.5x ATR swings", _m(pivot_engine="bw_fractals", min_atr_mult=1.5)),
        ("R2_T2_10_Pivot_Tight_ZigZag", "Track 2 · Wave/Pivots", "Tight ZigZag pivot sensitivity with v1.0 wave/exit rules", _m(pivot_engine="zigzag_tight")),
        # Track 3: Oscillators & Entry Scorecard Ablation
        ("R2_T3_01_Miner_DTosc_Cross", "Track 3 · Oscillators/Scorecard", "Require Miner DTosc(13,8,5,5) bullish (%SK > %SD, rising, %SK < 75)", _m(dtosc_cross=True)),
        ("R2_T3_02_Miner_DTosc_DualTF", "Track 3 · Oscillators/Scorecard", "Require trade-TF DTosc bullish + causal HTF DTosc bullish or turning <30", _m(dtosc_cross=True, dtosc_dual_tf=True)),
        ("R2_T3_03_Miner_DTosc_OS_Turn", "Track 3 · Oscillators/Scorecard", "Require fast Miner DTosc(8,5,3,3) %SK > %SD crossing up from <=35 oversold", _m(dtosc_os_turn=True)),
        ("R2_T3_04_BW_AO_Bull", "Track 3 · Oscillators/Scorecard", "Require Williams AO(5,34) bullish pattern or rising histogram", _m(ao_bull_or_turn=True)),
        ("R2_T3_05_BW_AO_Strict", "Track 3 · Oscillators/Scorecard", "Require strict Williams AO(5,34) Saucer, Zero-Cross, or Twin Peaks", _m(ao_strict=True)),
        ("R2_T3_06_Ablate_NoCandle", "Track 3 · Oscillators/Scorecard", "Ablation: remove Check 1 (Bullish Candle) -> require >= 2/4 remaining", _m(scorecard_mode="no_candle")),
        ("R2_T3_07_Ablate_NoVolSig", "Track 3 · Oscillators/Scorecard", "Ablation: remove Check 2 (Volume Signature) -> require >= 2/4 remaining", _m(scorecard_mode="no_vol_sig")),
        ("R2_T3_08_Ablate_NoRSIDiv", "Track 3 · Oscillators/Scorecard", "Ablation: remove Check 3 (RSI Divergence) -> require >= 2/4 remaining", _m(scorecard_mode="no_rsi_div")),
        ("R2_T3_09_Ablate_NoMomReclaim", "Track 3 · Oscillators/Scorecard", "Ablation: remove Check 4 (EMA/MACD Reclaim) -> require >= 2/4 remaining", _m(scorecard_mode="no_mom_reclaim")),
        ("R2_T3_10_Ablate_NoMAReclaim", "Track 3 · Oscillators/Scorecard", "Ablation: remove Check 5 (Major MA Reclaim) -> require >= 2/4 remaining", _m(scorecard_mode="no_ma_reclaim")),
        ("R2_T3_11_EntryScore_Ge3", "Track 3 · Oscillators/Scorecard", "Tighten Entry Reaction Scorecard threshold to >= 3/5 signs", _m(scorecard_mode="ge3")),
        ("R2_T3_12_Score_Replace_RSI_DTosc", "Track 3 · Oscillators/Scorecard", "Replace RSI Divergence check with Miner DTosc(13,8,5,5) bullish in >= 2/5", _m(scorecard_mode="replace_rsi_dtosc")),
        ("R2_T3_13_Score_Replace_Vol_AO", "Track 3 · Oscillators/Scorecard", "Replace Volume Signature check with Williams AO bullish/rising in >= 2/5", _m(scorecard_mode="replace_vol_ao")),
        ("R2_T3_14_Score_7Check_Ge3", "Track 3 · Oscillators/Scorecard", "Expand Entry Scorecard to 7 checks (5 Echo + DTosc + AO) requiring >= 3/7", _m(scorecard_mode="7check_ge3")),
    ]


# ---------------------------------------------------------------------------
# Runner & Parity Gate
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Run isolated Wave 2 Challengers (Tracks 2 & 3) with Dev/Holdout governance.")
    parser.add_argument("--rebuild-sidecars", action="store_true", help="Force rebuild Wave 2 sidecar cache.")
    parser.add_argument("--parity-only", action="store_true", help="Only run the Dev parity checks and exit.")
    args = parser.parse_args()

    t0 = time.time()
    items = _discover_work_items()
    sidecars_v1 = _ensure_sidecars(items, force_rebuild=False)
    sidecars_w2 = _ensure_wave2_sidecars(items, force_rebuild=args.rebuild_sidecars)
    set_a, dev_tapes, ho_tapes, _ = _load_tapes_split()
    champions = load_champions(CHAMPIONS_PATH)
    print(f"Loaded SetA={len(set_a)}, Dev={len(dev_tapes)}, Holdout={len(ho_tapes)}")

    workers = min(2, os.cpu_count() or 2)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        # Step 0: Parity sanity checks against R2_CHAMPION_V1 Dev
        print(f"\n{'=' * 110}\nPARITY SANITY CHECKS ON DEV (90 TICKERS)\n{'=' * 110}")
        for tf in ("weekly", "daily"):
            ch = champions[tf]
            base_n = int(ch["dev"]["n"])
            base_pf = float(ch["dev"]["pf"])
            base_spec = dict(CHAMPION_SPECS[tf])

            # 1) Scorecard 5-check reconstruction parity
            sc_par = _evaluate_wave2_tape_spec(
                dev_tapes, sidecars_v1, sidecars_w2, tf,
                {**base_spec, "scorecard_mode": "baseline_5check"},
            )["all"]
            sc_n_drift = abs(sc_par["n"] - base_n) / max(1, base_n)
            sc_pf_drift = abs(float(sc_par["pf"]) - base_pf)

            # 2) Alt Pivot Engine baseline_medium parity
            pv_par = _evaluate_alt_pivot_engine(
                pool, dev_tapes, sidecars_v1, sidecars_w2, tf,
                {**base_spec, "pivot_engine": "baseline_medium"},
            )["all"]
            pv_n_drift = abs(pv_par["n"] - base_n) / max(1, base_n)
            pv_pf_drift = abs(float(pv_par["pf"]) - base_pf)

            print(f"[{tf.upper()}] R2_CHAMPION_V1     | {_fmt_line('Dev', ch['dev'])}")
            print(f"[{tf.upper()}] Scorecard 5-chk par| {_fmt_line('Dev', sc_par)} | n_drift={sc_n_drift:.2%} PF_drift={sc_pf_drift:.2f}")
            print(f"[{tf.upper()}] AltPivot medium par| {_fmt_line('Dev', pv_par)} | n_drift={pv_n_drift:.2%} PF_drift={pv_pf_drift:.2f}")

            if sc_n_drift > 0.15 or sc_pf_drift > 0.15 or pv_n_drift > 0.15 or pv_pf_drift > 0.15:
                raise RuntimeError(
                    f"Parity check exceeded 15%/0.15 tolerance on {tf}: "
                    f"sc=({sc_n_drift:.2%}, {sc_pf_drift:.2f}) pv=({pv_n_drift:.2%}, {pv_pf_drift:.2f})"
                )

        if args.parity_only:
            print(f"\nParity-only checks passed in {time.time() - t0:.1f}s.")
            return

        # Step 1: Run Wave 2 Challengers on both Timeframes
        for tf in ("weekly", "daily"):
            ch = champions[tf]
            cb_dev_all = ch["dev"]
            cb_dev_bear = ch["dev_bear"]
            cb_ho_all = ch["holdout"]
            cb_ho_bear = ch["holdout_bear"]

            print(f"\n{'=' * 110}\nWAVE 2 CHALLENGERS — {tf.upper()} (DEV 90 SPLIT FIRST; LOCKED HOLDOUT 89 ONLY FOR DEV PASSERS)\n{'=' * 110}")

            dev_passers: list[tuple[str, float, float, dict[str, Any]]] = []

            def _eval_and_log(exp_id: str, track: str, hyp: str, spec: dict[str, Any]) -> bool:
                is_alt_pivot = "pivot_engine" in spec
                if is_alt_pivot:
                    res_a = _evaluate_alt_pivot_engine(pool, set_a, sidecars_v1, sidecars_w2, tf, spec)
                    res_dev = _evaluate_alt_pivot_engine(pool, dev_tapes, sidecars_v1, sidecars_w2, tf, spec)
                else:
                    res_a = _evaluate_wave2_tape_spec(set_a, sidecars_v1, sidecars_w2, tf, spec)
                    res_dev = _evaluate_wave2_tape_spec(dev_tapes, sidecars_v1, sidecars_w2, tf, spec)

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
                    if is_alt_pivot:
                        ho_res = _evaluate_alt_pivot_engine(pool, ho_tapes, sidecars_v1, sidecars_w2, tf, spec)
                    else:
                        ho_res = _evaluate_wave2_tape_spec(ho_tapes, sidecars_v1, sidecars_w2, tf, spec)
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
                if dev_ok and exp_id != "R2_W2_COMBO_Best_Plus_Trail":
                    dev_passers.append((exp_id, pf_v, csh_v, spec))

                print(f"  {exp_id:33s} | {_fmt_line('Dev', res_dev['all'])} | Bear={res_dev['bear_crash']['pf']} | {verdict}")
                if dev_ok and ho_res:
                    print(f"    -> HOLDOUT VAULT VERDICT        | {_fmt_line('HO ', ho_res['all'])} | Bear={ho_res['bear_crash']['pf']} | {'; '.join(ho_reasons)}")
                return dev_ok

            for exp_id, track, hyp, spec in _wave2_challengers(tf, CHAMPION_SPECS[tf]):
                _eval_and_log(exp_id, track, hyp, spec)

            if dev_passers:
                dev_passers.sort(key=lambda x: (-x[1], -x[2]))
                best_id, _, _, best_spec = dev_passers[0]
                trail_mode = "atr30" if tf == "weekly" else "atr25"
                combo_spec = dict(best_spec)
                combo_spec.update({
                    "runner_trail": trail_mode,
                    "uncap_3r": True,
                    "ignore_fib_target_on_runner": True,
                })
                _eval_and_log(
                    "R2_W2_COMBO_Best_Plus_Trail",
                    "Wave 2 + Wave 1 Combo",
                    f"Best Wave 2 Dev passer ({best_id}) + {trail_mode.upper()} NoCap Runner Trail",
                    combo_spec,
                )

    render_experiment_log(CHAMPIONS_PATH, EXPERIMENTS_PATH, LOG_PATH)
    print(f"\nUpdated {LOG_PATH} (total time {time.time() - t0:.1f}s).")


if __name__ == "__main__":
    main()
