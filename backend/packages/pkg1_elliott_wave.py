"""Package 1 — Enhanced Elliott Wave & Trend Structure (Echo Analysis Specification).

Implements:
- Strictly wick-to-wick ZigZag pivot engine across Tight / Medium / Wide sensitivities
- Log-scale Fibonacci math on Weekly/Monthly (and any >100% swing); linear on smaller Daily swings
- Strict separation of 2-point Retracement (W2, W4, corrections) vs 3-point Extension (W3, W5, Wave C)
- Hard Elliott Wave impulse rules (W2 close invalidation, W3 never shortest, W4 overlap toggle)
- Dual-method Wave 5 Target Confluence (Method A 2.618 from W2 + Method B 0.618-1.0 from W4)
- Support Hierarchy (50/200 Daily/Weekly/Monthly MAs, MA flips, touch count, Fib+Fib stacking)
- Correction Classifier (Zigzag, Regular/Expanded/Running Flat, Triangle, Complex W-X-Y, Alternation)
- Entry Reaction Scorecard, A+ High-Conviction Setup Detector, Wave 5 Exhaustion Scorecard (>=3/5 alert)
- Context-aware Echo Analysis playbook commentary & 4-category Pre-Buy Checklist
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from backend.packages.base import (
    CommentaryBlock,
    Levels,
    PackageResult,
    PreBuyCategory,
    RuleCheck,
    Scorecard,
    StatusType,
)
from backend.packages.pkg1_backtest import LONG_BADGES, run_walk_forward_backtest, spy_state_as_of
from backend.packages.pkg1_wave_history import build_two_degree_wave_structure
from backend.resample import compute_atr, compute_ema, compute_macd, compute_rsi, compute_sma


@dataclass(frozen=True)
class Pivot:
    idx: int
    date: str
    price: float
    kind: str  # "low" or "high"


def _nanmax(arr: np.ndarray) -> float | None:
    valid = arr[~np.isnan(arr)]
    return float(np.max(valid)) if len(valid) > 0 else None


def _nanmin(arr: np.ndarray) -> float | None:
    valid = arr[~np.isnan(arr)]
    return float(np.min(valid)) if len(valid) > 0 else None


def _compute_ewo_array(close_s: pd.Series) -> np.ndarray:
    """Compute Elliott Wave Oscillator (5-SMA minus 35-SMA as % of 35-SMA)."""
    sma5 = compute_sma(close_s, 5).to_numpy(dtype=float)
    sma35 = compute_sma(close_s, 35).to_numpy(dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(np.abs(sma35) > 1e-9, (sma5 - sma35) / sma35 * 100.0, np.nan)


def _compute_live_htf_state(weekly_df: pd.DataFrame | None) -> dict[str, bool]:
    """Compute live point-in-time Weekly trend & bearish status from the latest Weekly bar."""
    if weekly_df is None or len(weekly_df) < 15:
        return {"above_50wma": True, "weekly_bearish": False}

    w0 = max(0, len(weekly_df) - 180)
    win_df = weekly_df.iloc[w0:]
    close_s = win_df["close"]
    sma50_arr = compute_sma(weekly_df["close"], 50).to_numpy(dtype=float)
    sma200_arr = compute_sma(weekly_df["close"], 200).to_numpy(dtype=float)
    v50 = float(sma50_arr[-1]) if not np.isnan(sma50_arr[-1]) else None
    v200 = float(sma200_arr[-1]) if not np.isnan(sma200_arr[-1]) else None
    is_above_50 = bool(v50 is None or float(close_s.iloc[-1]) >= v50)
    ma_h = {
        "sma_50_d": None,
        "sma_200_d": None,
        "sma_50_w": v50,
        "sma_200_w": v200,
        "sma_50_m": None,
        "sma_200_m": None,
    }
    snap = _evaluate_variant(
        df=win_df,
        timeframe="weekly",
        sensitivity="medium",
        allow_diagonal_overlap=False,
        ma_hierarchy=ma_h,
        mtf_bullish_div=False,
        include_history=False,
        include_backtest=False,
    )
    is_bear = (snap.get("status") == "bearish") or (
        snap.get("badge") in ("W5 Exhaustion", "Wave B Trap", "W–X–Y Alert")
    )
    return {"above_50wma": is_above_50, "weekly_bearish": bool(is_bear)}


def _build_spy_regime_timeline(spy_df: pd.DataFrame | None) -> dict[str, Any] | None:
    """Compute causal Daily SPY 200 DMA & Golden Cross regime timeline for Package 1 v1.2."""
    if spy_df is None or len(spy_df) < 15:
        return None
    d_dates = [idx.strftime("%Y-%m-%d") for idx in spy_df.index]
    cl = spy_df["close"].to_numpy(dtype=float)
    s50 = compute_sma(spy_df["close"], 50).to_numpy(dtype=float)
    s200 = compute_sma(spy_df["close"], 200).to_numpy(dtype=float)
    d_above_200 = [bool(np.isnan(s200[i]) or cl[i] >= s200[i]) for i in range(len(spy_df))]
    d_50_gt_200 = [bool(np.isnan(s50[i]) or np.isnan(s200[i]) or s50[i] > s200[i]) for i in range(len(spy_df))]
    latest = {
        "above_200d": d_above_200[-1],
        "sma50_gt_200d": d_50_gt_200[-1],
        "spy_close": round(float(cl[-1]), 2),
        "spy_sma50": round(float(s50[-1]), 2) if not np.isnan(s50[-1]) else None,
        "spy_sma200": round(float(s200[-1]), 2) if not np.isnan(s200[-1]) else None,
    }
    return {
        "d_dates": d_dates,
        "d_above_200": d_above_200,
        "d_50_gt_200": d_50_gt_200,
        "latest": latest,
    }


# ---------------------------------------------------------------------------
# 1.1 Charting & Fibonacci Math (Wick-to-Wick, Log vs Linear, 2-pt vs 3-pt)
# ---------------------------------------------------------------------------

def should_use_log_scale(timeframe: str, low_price: float, high_price: float) -> bool:
    """Use logarithmic scale on Weekly/Monthly charts or any swing > 100%."""
    if timeframe.lower() in ("weekly", "monthly"):
        return True
    return bool(low_price > 0 and high_price / low_price - 1.0 > 1.0)


def fib_retracement(start_price: float, end_price: float, ratio: float, use_log: bool) -> float:
    """2-point Fibonacci Retracement tool (strictly for pullbacks: W2, W4, post-impulse)."""
    if use_log and start_price > 0 and end_price > 0:
        log_s = math.log(start_price)
        log_e = math.log(end_price)
        return float(math.exp(log_e - ratio * (log_e - log_s)))
    return float(end_price - ratio * (end_price - start_price))


def fib_extension(p1: float, p2: float, p3: float, ratio: float, use_log: bool) -> float:
    """3-point Trend-Based Fibonacci Extension (strictly for forward targets: W3, W5, Wave C)."""
    if use_log and p1 > 0 and p2 > 0 and p3 > 0:
        return float(p3 * math.exp(ratio * (math.log(p2) - math.log(p1))))
    return float(p3 + ratio * (p2 - p1))


def fib_retrace_ratio(start_price: float, end_price: float, test_price: float, use_log: bool) -> float:
    """Calculate how far test_price retraced the move from start_price -> end_price."""
    if use_log and start_price > 0 and end_price > 0 and test_price > 0:
        denom = math.log(end_price) - math.log(start_price)
        if abs(denom) < 1e-9:
            return 0.0
        return float((math.log(end_price) - math.log(test_price)) / denom)
    denom = end_price - start_price
    if abs(denom) < 1e-9:
        return 0.0
    return float((end_price - test_price) / denom)


def wave_magnitude(p1: float, p2: float, use_log: bool) -> float:
    """Measure wave length in log space (when log scale) or absolute price."""
    if use_log and p1 > 0 and p2 > 0:
        return abs(math.log(p2) - math.log(p1))
    return abs(p2 - p1)


def detect_zigzag_pivots(
    df: pd.DataFrame,
    sensitivity: str = "medium",
    timeframe: str = "daily",
    dates: list[str] | None = None,
    atr_series: pd.Series | None = None,
) -> list[Pivot]:
    """Strictly wick-to-wick (High/Low) ZigZag pivot detector."""
    if len(df) < 15:
        return []

    highs = df["high"].to_numpy(dtype=float)
    lows = df["low"].to_numpy(dtype=float)
    closes = df["close"].to_numpy(dtype=float)
    date_list = dates if dates is not None else [idx.strftime("%Y-%m-%d") for idx in df.index]

    atr = atr_series if atr_series is not None else compute_atr(df, 14)
    atr_pct = float((atr / df["close"]).dropna().tail(60).median()) if not atr.dropna().empty else 0.03

    if timeframe == "weekly":
        # (min_pct, atr_mult, max_cap) — strictly separated ceilings for volatile small-caps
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

    pivots: list[Pivot] = []
    trend = 0  # 1 = up seeking high, -1 = down seeking low
    extreme_idx = 0
    extreme_high = highs[0]
    extreme_low = lows[0]
    extreme_high_idx = 0
    extreme_low_idx = 0

    for i in range(1, len(df)):
        h = highs[i]
        lo = lows[i]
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
                pivots.append(Pivot(extreme_low_idx, date_list[extreme_low_idx], float(extreme_low), "low"))
                trend = 1
                extreme_idx = i
                extreme_high = h
            elif down_move >= threshold:
                pivots.append(Pivot(extreme_high_idx, date_list[extreme_high_idx], float(extreme_high), "high"))
                trend = -1
                extreme_idx = i
                extreme_low = lo
        elif trend == 1:
            if h >= extreme_high:
                extreme_high = h
                extreme_idx = i
            elif extreme_high > 0 and (1.0 - lo / extreme_high) >= threshold:
                pivots.append(Pivot(extreme_idx, date_list[extreme_idx], float(extreme_high), "high"))
                trend = -1
                extreme_idx = i
                extreme_low = lo
        else:
            if lo <= extreme_low:
                extreme_low = lo
                extreme_idx = i
            elif extreme_low > 0 and (h / extreme_low - 1.0) >= threshold:
                pivots.append(Pivot(extreme_idx, date_list[extreme_idx], float(extreme_low), "low"))
                trend = 1
                extreme_idx = i
                extreme_high = h

    # Append active right-edge extreme pivot if meaningful
    if trend == 1 and (not pivots or pivots[-1].idx != extreme_idx):
        pivots.append(Pivot(extreme_idx, date_list[extreme_idx], float(extreme_high), "high"))
    elif trend == -1 and (not pivots or pivots[-1].idx != extreme_idx):
        pivots.append(Pivot(extreme_idx, date_list[extreme_idx], float(extreme_low), "low"))

    # If the last bar itself is further than last confirmed pivot in the opposite direction (>35% of threshold)
    if pivots:
        last = pivots[-1]
        end_i = len(df) - 1
        if end_i > last.idx:
            if last.kind == "high" and lows[end_i] < last.price * (1.0 - threshold * 0.45):
                sub_i = last.idx + int(np.argmin(lows[last.idx :]))
                if sub_i > last.idx:
                    pivots.append(Pivot(sub_i, date_list[sub_i], float(lows[sub_i]), "low"))
            elif last.kind == "low" and highs[end_i] > last.price * (1.0 + threshold * 0.45):
                sub_i = last.idx + int(np.argmax(highs[last.idx :]))
                if sub_i > last.idx:
                    pivots.append(Pivot(sub_i, date_list[sub_i], float(highs[sub_i]), "high"))
    elif len(df) >= 2:
        min_i = int(np.argmin(lows))
        max_i = int(np.argmax(highs))
        if min_i < max_i:
            pivots = [
                Pivot(min_i, date_list[min_i], float(lows[min_i]), "low"),
                Pivot(max_i, date_list[max_i], float(highs[max_i]), "high"),
            ]
        else:
            pivots = [
                Pivot(max_i, date_list[max_i], float(highs[max_i]), "high"),
                Pivot(min_i, date_list[min_i], float(lows[min_i]), "low"),
            ]

    # Ensure strictly alternating pivot kinds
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


# ---------------------------------------------------------------------------
# 1.3 Support Hierarchy, MA Flips, Touch Count & Divergence Helpers
# ---------------------------------------------------------------------------

def _detect_rsi_bullish_divergence(
    df: pd.DataFrame,
    rsi: pd.Series,
    lookback: int = 55,
) -> tuple[bool, bool, str]:
    """Return (has_bullish_div, is_oversold, detail) with strict invalidation if RSI breaks prior low."""
    sub = df.tail(lookback)
    sub_rsi = rsi.tail(lookback)
    if len(sub) < 20:
        return False, False, "Insufficient bars for RSI divergence"

    lows = sub["low"].to_numpy(dtype=float)
    rvals = sub_rsi.to_numpy(dtype=float)
    mid = len(lows) // 2

    first_i = int(np.argmin(lows[:mid]))
    second_i = mid + int(np.argmin(lows[mid:]))
    latest_rsi = float(rvals[-1])
    min_recent_rsi = float(np.min(rvals[-10:]))
    oversold = min_recent_rsi <= 35.0 or latest_rsi <= 38.0

    # Strict invalidation: if price breaks below second_i low AND RSI also breaks below its low
    if lows[-1] < lows[second_i] and rvals[-1] < rvals[second_i]:
        return False, oversold, "Divergence invalidated (price and RSI both broke prior lows)"

    price_lower_low = lows[second_i] <= lows[first_i] * 1.015
    rsi_higher_low = rvals[second_i] > rvals[first_i] + 2.0
    if price_lower_low and rsi_higher_low and rvals[first_i] <= 42.0:
        return (
            True,
            oversold,
            f"Bullish RSI div: low {lows[first_i]:.2f}->{lows[second_i]:.2f} while RSI rose {rvals[first_i]:.1f}->{rvals[second_i]:.1f}",
        )
    return False, oversold, f"Latest RSI(14)={latest_rsi:.1f} (recent low {min_recent_rsi:.1f})"


def _detect_rsi_bearish_divergence(
    df: pd.DataFrame,
    rsi: pd.Series,
    w3_idx: int,
    w5_idx: int,
) -> tuple[bool, str]:
    """Check if Wave 5 price exceeded Wave 3 while RSI made a lower high."""
    if w3_idx < 0 or w5_idx <= w3_idx or w5_idx >= len(df):
        return False, "No Wave 3->5 swing pair to compare"
    w3_win = slice(max(0, w3_idx - 3), min(len(df), w3_idx + 4))
    w5_win = slice(max(0, w5_idx - 3), min(len(df), w5_idx + 4))
    w3_rsi = float(rsi.iloc[w3_win].max())
    w5_rsi = float(rsi.iloc[w5_win].max())
    w3_h = float(df["high"].iloc[w3_idx])
    w5_h = float(df["high"].iloc[w5_idx])
    if w5_h >= w3_h and w5_rsi < w3_rsi - 2.0:
        return True, f"Price {w3_h:.2f}->{w5_h:.2f} while RSI fell {w3_rsi:.1f}->{w5_rsi:.1f}"
    return False, f"W3 RSI {w3_rsi:.1f} vs W5 RSI {w5_rsi:.1f}"


def _detect_bullish_candle(df: pd.DataFrame) -> tuple[bool, str]:
    """Detect Hammer (long lower wick) or Bullish Engulfing in the last 3 candles."""
    tail = df.tail(4)
    if len(tail) < 2:
        return False, "Insufficient bars"
    for i in range(1, len(tail)):
        o, h, lo, c = (
            float(tail["open"].iloc[i]),
            float(tail["high"].iloc[i]),
            float(tail["low"].iloc[i]),
            float(tail["close"].iloc[i]),
        )
        po, pc = float(tail["open"].iloc[i - 1]), float(tail["close"].iloc[i - 1])
        rng = max(h - lo, 1e-9)
        body = abs(c - o)
        lower_wick = min(o, c) - lo
        upper_wick = h - max(o, c)
        if lower_wick >= max(body * 1.8, rng * 0.48) and upper_wick <= rng * 0.30 and c >= lo + rng * 0.55:
            return True, "Hammer rejection wick at support"
        if pc < po and c > o and o <= pc * 1.01 and c >= po * 0.995:
            return True, "Bullish engulfing close"
        if i == len(tail) - 1 and c > o and (c - o) / rng >= 0.58 and c > pc * 1.015:
            return True, "Strong bullish expansion close"
    return False, "No hammer or bullish engulfing confirmation yet"


def _detect_volume_signature(df: pd.DataFrame) -> tuple[bool, str]:
    """Detect (a) selling dry-up + bounce expansion OR (b) capitulation climax spike + bounce."""
    if len(df) < 30:
        return False, "Insufficient volume history"
    vol = df["volume"].to_numpy(dtype=float)
    close = df["close"].to_numpy(dtype=float)
    avg20 = float(np.mean(vol[-30:-5])) if np.mean(vol[-30:-5]) > 0 else 1.0
    pullback_vol = float(np.mean(vol[-18:-4]))
    recent_vol = float(np.max(vol[-4:]))
    climax_vol = float(np.max(vol[-10:-1]))
    bouncing = close[-1] > float(np.min(close[-7:-1])) * 1.015

    dry_up_then_expand = pullback_vol < avg20 * 0.92 and recent_vol > avg20 * 1.25 and bouncing
    capitulation_bounce = climax_vol > avg20 * 1.85 and bouncing
    if dry_up_then_expand:
        return True, f"Volume dried up ({pullback_vol/avg20:.2f}x) then expanded ({recent_vol/avg20:.2f}x) on bounce"
    if capitulation_bounce:
        return True, f"Capitulation climax spike ({climax_vol/avg20:.2f}x avg) followed by bounce"
    return False, f"Recent vol {recent_vol/avg20:.2f}x vs 20-bar avg"


def _detect_ma_flip_or_reclaim(
    df: pd.DataFrame,
    ma_hierarchy: dict[str, float | None],
    support_anchor: float | None = None,
) -> tuple[bool, bool, str, list[tuple[str, float, float]]]:
    """Check MA hierarchy proximity, Resistance-to-Support flip, or MA failure."""
    close = float(df["close"].iloc[-1])
    vol = df["volume"].to_numpy(dtype=float)
    avg_vol = float(np.mean(vol[-25:-1])) if len(vol) >= 26 else max(float(np.mean(vol)), 1.0)
    last_vol = float(vol[-1]) if len(vol) else 0.0

    # Weighted hierarchy: longer period carries higher weight (200 WMA >> 200 DMA >> 50 DMA)
    weighted_mas: list[tuple[str, float | None, float]] = [
        ("200 MMA", ma_hierarchy.get("sma_200_m"), 5.0),
        ("200 WMA", ma_hierarchy.get("sma_200_w"), 4.5),
        ("50 MMA", ma_hierarchy.get("sma_50_m"), 3.5),
        ("200 DMA", ma_hierarchy.get("sma_200_d"), 3.0),
        ("50 WMA", ma_hierarchy.get("sma_50_w"), 2.5),
        ("50 DMA", ma_hierarchy.get("sma_50_d"), 1.5),
    ]

    near_supports: list[tuple[str, float, float]] = []
    reclaimed = False
    ma_failed = False
    notes: list[str] = []

    sma50 = compute_sma(df["close"], 50)
    sma200 = compute_sma(df["close"], 200)

    for label, val, weight in weighted_mas:
        if val is None or val <= 0:
            continue
        dist = (close - val) / val
        anchor_near = (
            support_anchor is not None
            and support_anchor > 0
            and abs(support_anchor - val) / val <= 0.06
        )
        if (-0.05 <= dist <= 0.08) or anchor_near:
            near_supports.append((label, val, weight))
        if -0.06 <= dist < -0.015 and last_vol > avg_vol * 1.25:
            ma_failed = True
            notes.append(f"Decisive close below {label} (${val:.2f}) on {last_vol/avg_vol:.1f}x vol")

    # Check break & low-volume retest flip on 50 or 200 period MA of current timeframe
    for ma_label, ma_series in (("200 MA", sma200), ("50 MA", sma50)):
        if ma_series.dropna().empty or len(df) < 25:
            continue
        ma_tail = ma_series.tail(25).to_numpy(dtype=float)
        c_tail = df["close"].tail(25).to_numpy(dtype=float)
        l_tail = df["low"].tail(25).to_numpy(dtype=float)
        v_tail = df["volume"].tail(25).to_numpy(dtype=float)
        if np.isnan(ma_tail[-1]):
            continue
        broke_above = any(c_tail[k] > ma_tail[k] and c_tail[k - 1] <= ma_tail[k - 1] for k in range(1, 18) if not np.isnan(ma_tail[k]))
        retested = any(abs(l_tail[k] - ma_tail[k]) / ma_tail[k] <= 0.03 and v_tail[k] <= avg_vol * 0.95 for k in range(12, 24) if not np.isnan(ma_tail[k]))
        holding = c_tail[-1] >= ma_tail[-1] * 0.995
        if broke_above and retested and holding:
            reclaimed = True
            notes.append(f"Resistance-to-support flip & low-vol retest holding {ma_label} (${ma_tail[-1]:.2f})")
        elif holding and c_tail[-1] > ma_tail[-1] and any(c_tail[k] < ma_tail[k] for k in range(max(0, len(c_tail) - 10), len(c_tail) - 1) if not np.isnan(ma_tail[k])):
            reclaimed = True
            notes.append(f"Reclaimed {ma_label} (${ma_tail[-1]:.2f})")

    if not reclaimed and near_supports and not ma_failed:
        top_label, top_val, _ = near_supports[0]
        if close >= top_val * 0.99:
            reclaimed = True
            notes.append(f"Holding above {top_label} (${top_val:.2f})")

    detail = "; ".join(notes) if notes else (
        f"Nearest major MA: {near_supports[0][0]} (${near_supports[0][1]:.2f})"
        if near_supports
        else "Price away from major 50/200 MA cluster"
    )
    return reclaimed, ma_failed, detail, near_supports


def _count_structural_touches(pivots: list[Pivot], level: float, band_pct: float = 0.035) -> int:
    """Count prior structural swing highs/lows that respected a price band."""
    if level <= 0:
        return 0
    return sum(1 for p in pivots if abs(p.price - level) / level <= band_pct)


# ---------------------------------------------------------------------------
# 1.4 Correction Classifier & Part 2 Context-Aware Commentary
# ---------------------------------------------------------------------------

def _classify_abc_correction(
    a_start: float,
    a_end: float,
    b_end: float,
    c_price: float,
    use_log: bool,
    prior_pivots: list[Pivot],
) -> tuple[str, list[float], str]:
    """Classify Zigzag, Regular/Expanded/Running Flat, Triangle, or Complex W-X-Y."""
    b_retrace = fib_retrace_ratio(a_start, a_end, b_end, use_log)
    c_ext_618 = fib_extension(a_start, a_end, b_end, 0.618, use_log)
    c_ext_100 = fib_extension(a_start, a_end, b_end, 1.0, use_log)
    c_ext_1272 = fib_extension(a_start, a_end, b_end, 1.272, use_log)
    c_ext_1618 = fib_extension(a_start, a_end, b_end, 1.618, use_log)

    # Check Contracting Triangle (5 swings with strictly lower highs AND higher lows)
    if len(prior_pivots) >= 6:
        last5 = prior_pivots[-5:]
        highs_t = [p.price for p in last5 if p.kind == "high"]
        lows_t = [p.price for p in last5 if p.kind == "low"]
        ranges = [abs(last5[i + 1].price - last5[i].price) for i in range(4)]
        converging_highs = len(highs_t) >= 2 and all(highs_t[i] > highs_t[i + 1] for i in range(len(highs_t) - 1))
        converging_lows = len(lows_t) >= 2 and all(lows_t[i] < lows_t[i + 1] for i in range(len(lows_t) - 1))
        if converging_highs and converging_lows and ranges[0] > ranges[1] > ranges[2]:
            thrust = abs(last5[1].price - last5[0].price)
            return (
                "Triangle (3-3-3-3-3)",
                [round(min(lows_t), 2), round(max(lows_t), 2)],
                f"Contracting A-E triangle detected; projected A-B thrust target ~${c_price + thrust:.2f}",
            )

    if b_retrace > 1.05:
        if c_price < a_end * 0.99:
            return (
                "Expanded Flat (3-3-5)",
                [round(min(c_ext_1272, c_ext_100), 2), round(max(c_ext_1272, c_ext_100), 2)],
                f"Wave B exceeded A start ({b_retrace*100:.0f}%); C targeting 1.0–1.272 ext (${c_ext_100:.2f}–${c_ext_1272:.2f}, max 1.618 @ ${c_ext_1618:.2f})",
            )
        return (
            "Running Flat (3-3-5) — Rare, verify count",
            [round(min(a_end, c_ext_100), 2), round(max(a_end, c_ext_100), 2)],
            f"Wave B broke past A start ({b_retrace*100:.0f}%) while C held above A low — Rare, verify count",
        )
    if b_retrace >= 0.85:
        return (
            "Regular Flat (3-3-5)",
            [round(min(a_end, c_ext_100), 2), round(max(a_end, c_ext_100), 2)],
            f"Wave B retraced {b_retrace*100:.0f}% of A; Regular Flat C target near A low (${a_end:.2f})",
        )
    return (
        "Zigzag (5-3-5)",
        [round(min(c_ext_100, c_ext_618), 2), round(max(c_ext_100, c_ext_618), 2)],
        f"Wave B retraced {b_retrace*100:.0f}% of A (0.50-0.786 zone); C targets 0.618x (${c_ext_618:.2f}) – 1.0x (${c_ext_100:.2f})",
    )


def _build_commentary(
    wave_phase: str,
    levels: Levels,
    w5_exhaustion_triggered: bool = False,
    wxy_alert: bool = False,
) -> CommentaryBlock:
    """Build Part 2 Context-Aware Echo Analysis Playbook Commentary."""
    if wave_phase in ("wave_2", "wave_4", "wave_c", "complex_wxy"):
        inv_txt = f"${levels.invalidation:.2f}" if levels.invalidation else "confluence cluster low"
        warn = (
            "Possible W-X-Y Complex Correction — avoid forcing a new Wave 1 until structure reclaims resistance."
            if wxy_alert
            else None
        )
        return CommentaryBlock(
            phase_label="Pullback Zone Playbook (Wave 2 / Wave 4 / Wave C)",
            reminder="The level tells you where to look. The reaction tells you whether to act. Do not buy the level blind, and never buy purely because RSI is under 30.",
            warning=warn,
            action_plan=[
                "Starter: Take a small entry only after >= 2 Entry Reaction signs trigger (or on a high-confluence MA breakout).",
                "Add Heavily: Scale in on the low-volume retest that bounces with returning volume, or upon reclaiming the 50 / 200 DMA.",
                f"Stop Placement: Place stop below the full confluence cluster (invalidation close below {inv_txt}), never just under a single thin line.",
            ],
            failed_level_protocol="If a daily candle closes decisively below the zone/MA on heavy volume with no RSI divergence: cut the starter and walk away. Do NOT average down. Old support is now resistance; watch the next zone down (e.g. 0.886).",
        )

    if wave_phase == "wave_b":
        return CommentaryBlock(
            phase_label="Wave B Counter-Trend Playbook",
            reminder="Never underestimate Wave B — it can look like a new uptrend while Wave C is still ahead.",
            warning="Expanded Flat Trap Risk: Do not chase strength near or above the start of Wave A.",
            action_plan=[
                "Treat strictly as a short-term counter-trend bounce targeting 0.50 – 0.786 of Wave A.",
                "Protect gains quickly and wait for a complete 3-wave A-B-C pullback into confluence before committing core size.",
            ],
            failed_level_protocol="A sharp rejection out of the 0.50–0.786 Wave A retracement confirms Wave C downward leg is underway.",
        )

    if wave_phase == "wave_5":
        return CommentaryBlock(
            phase_label="Late-Stage Wave 5 Playbook",
            reminder="Most people buy Wave 5. Once Wave 5 ends, the entire 1–5 impulse gets corrected—not just Wave 5.",
            warning=(
                "Wave 5 Exhaustion Triggered (>= 3/5 warning signs) — Avoid Chasing."
                if w5_exhaustion_triggered
                else "Late-stage advance: prioritize risk management over fresh entries."
            ),
            action_plan=[
                "Tighten trailing stops or scale out into the Method A (2.618 from W2) / Method B (0.618–1.0 from W4) Fib target confluence zone.",
                "If breaking out of a Wave 4 triangle, take profit at the measured A–B thrust target.",
                "Avoid buying the first bounce after a Wave 5 top — it is typically a Wave B bull trap.",
            ],
            failed_level_protocol="A heavy-volume close below the 9/21 EMA or Wave 5 rising-wedge trendline confirms impulse completion.",
        )

    return CommentaryBlock(
        phase_label="Wave 3 Impulse Trend Playbook",
        reminder="Wave 3 is the primary institutional expansion phase (typically targeting the 1.618 3-point extension).",
        warning=None,
        action_plan=[
            "Hold core Wave 2 entries while price stays above the 21 EMA and Wave 1 breakout structure.",
            "Watch for moderate stall at 1.272, primary profit/trim reaction at 1.618, and verify wave degree if price extends into 2.0–2.618.",
            "Do not chase vertical extensions; wait for a shallow Wave 4 (0.382–0.50) pullback that stays above Wave 1 High.",
        ],
        failed_level_protocol="A close back below Wave 1 High shifts the count into a corrective structure rather than a clean Wave 3 impulse.",
    )


def _build_trade_plan(
    timeframe: str,
    status: StatusType,
    badge: str,
    wave_phase: str,
    close: float,
    last_bar_high: float,
    levels: Levels,
    w1_top: Pivot | None,
    corr_tl_price: float | None,
    corr_tl_break: bool,
    w2_time_ratio: float | None,
    alt_violation: bool,
    ewo_w3_peak_ok: bool,
    ewo_w4_reset_ok: bool,
    w3_por: bool,
    eff_htf: dict[str, bool],
    w5_score: int | None,
    w5_confirm_ok: bool,
    vol_ratio: float,
    vol3_max_ratio: float,
    eff_spy: dict[str, Any] | None = None,
    atr_14: float | None = None,
) -> dict[str, Any]:
    """Build timeframe-specific Actionable Trade Plan aligned with Package 1 v1.2 Champions."""
    is_weekly = timeframe == "weekly"
    spy_info = eff_spy or {
        "above_200d": True,
        "sma50_gt_200d": True,
        "spy_close": None,
        "spy_sma50": None,
        "spy_sma200": None,
    }
    strategy_profile = (
        "Weekly v1.2 · SPY 50>200 DMA + EWO W4 + W3 POR + 3.0× ATR Runner"
        if is_weekly
        else "Daily v1.1 · SPY>=200D + 1-Bar Buy-Stop + 2.5× ATR Runner"
    )
    stop_price = round(float(levels.invalidation), 2) if levels.invalidation is not None else None
    raw_tgt = (
        float(levels.target_zone[0])
        if (levels.target_zone and len(levels.target_zone) >= 1)
        else (float(levels.target) if levels.target is not None else None)
    )

    if status == "bullish":
        action = "ENTER_LONG" if is_weekly else "BUY_STOP"
        entry_trigger = round(close, 2) if is_weekly else round(last_bar_high, 2)
    elif badge in ("W5 Exhaustion", "Wave B Trap", "W–X–Y Alert"):
        action = "TAKE_PROFIT_WARN"
        entry_trigger = round(float(levels.support), 2) if levels.support is not None else round(close, 2)
    elif status == "bearish":
        action = "AVOID"
        entry_trigger = round(float(levels.support), 2) if levels.support is not None else None
    else:
        action = "WAIT_CONFIRMATION"
        if levels.support is not None:
            entry_trigger = round(float(levels.support), 2)
        else:
            entry_trigger = round(close, 2)

    partial_15r_price: float | None = None
    target_price: float | None = round(raw_tgt, 2) if raw_tgt is not None else None
    reward_risk_ratio: float | None = None
    if entry_trigger is not None and stop_price is not None and entry_trigger > stop_price * 1.005:
        risk = entry_trigger - stop_price
        if is_weekly:
            partial_15r_price = round(entry_trigger + 1.5 * risk, 2)
            if raw_tgt is not None and raw_tgt > entry_trigger:
                reward_risk_ratio = round((raw_tgt - entry_trigger) / risk, 2)
        elif raw_tgt is not None and raw_tgt > entry_trigger:
            partial_15r_price = round(min(raw_tgt, entry_trigger + 1.5 * risk), 2)
            reward_risk_ratio = round((raw_tgt - entry_trigger) / risk, 2)

    atr_note = f" (~${atr_14:.2f}/bar)" if atr_14 is not None else ""
    exit_rule = (
        f"Scale 33% at +1.5R; trail remaining 67% with 3.0× ATR(14) Chandelier close stop{atr_note} (BE floor, uncapped runner)."
        if is_weekly
        else f"Scale 33% at +1.5R; trail remaining 67% with 2.5× ATR(14) Chandelier close stop{atr_note} (BE floor) to Fib target."
    )
    if status == "bullish":
        entry_rule = (
            f"Weekly confirmed: enter next open near ${entry_trigger:.2f} with close stop < ${stop_price:.2f}."
            if (is_weekly and entry_trigger is not None and stop_price is not None)
            else f"Place 1-bar buy-stop above ${entry_trigger:.2f} (cancels if next day fails to break high)."
            if entry_trigger is not None
            else "Enter on confirmed upside trigger above signal bar high."
        )
    elif action == "TAKE_PROFIT_WARN":
        entry_rule = "Avoid initiating longs; trim strength or trail protective stops tighter."
    elif badge == "Regime Caution (SPY 50<=200)":
        entry_rule = "Wait for SPY 50 DMA > 200 DMA before entering weekly longs."
    elif badge == "Regime Caution (SPY<200)":
        entry_rule = "SPY is below its 200 DMA; Daily v1.1 waits for SPY >= 200 DMA before arming 1-bar buy-stops."
    elif badge == "W4 Weak EWO":
        entry_rule = "Wave 4 lacked EWO peak/reset confirmation; wait for fresh impulse or stronger W4 reset."
    else:
        entry_rule = "Stand aside until structural confirmation + >= 2/5 Entry Reaction checks align."

    htf_aligned = bool(eff_htf.get("above_50wma", True) and not eff_htf.get("weekly_bearish", False))
    spy_above_200 = bool(spy_info.get("above_200d", True))
    spy_50_gt_200 = bool(spy_info.get("sma50_gt_200d", True))
    spy_c = spy_info.get("spy_close")
    spy_s50 = spy_info.get("spy_sma50")
    spy_s200 = spy_info.get("spy_sma200")
    in_w5 = wave_phase == "wave_5"

    if is_weekly:
        w4_ewo_applicable = wave_phase == "wave_4"
        w4_ewo_passed = True if not w4_ewo_applicable else bool(ewo_w3_peak_ok and ewo_w4_reset_ok)
        spy_w_detail = (
            f"SPY 50 DMA (${spy_s50:.2f}) {'>' if spy_50_gt_200 else '<='} 200 DMA (${spy_s200:.2f})"
            if (spy_s50 is not None and spy_s200 is not None)
            else ("SPY 50 > 200 DMA (Golden Cross)" if spy_50_gt_200 else "SPY 50 <= 200 DMA (longs blocked)")
        )
        active_gates = [
            {
                "label": "EWO (5–35) W3 Peak > W1 & W4 Reset",
                "passed": w4_ewo_passed,
                "detail": (
                    "W3 EWO peaked above W1 and reset <= 35%"
                    if (w4_ewo_applicable and w4_ewo_passed)
                    else "Weak W3/W4 EWO signature"
                    if w4_ewo_applicable
                    else "Applies during Wave 4 pullbacks (pass in current phase)"
                ),
            },
            {
                "label": "W3 Point-of-Recognition Breakout (POR)",
                "passed": bool(w3_por),
                "detail": (
                    f"Breakout above W1 (${w1_top.price:.2f}) on {max(vol_ratio, vol3_max_ratio):.2f}x vol"
                    if (w3_por and w1_top)
                    else "Not currently triggering fresh W3 volume breakout"
                ),
            },
            {
                "label": "Strict W5 Exhaustion Filter (below EMA9 and EWO Div or 2–4 TL)",
                "passed": bool(not in_w5 or w5_score is None or w5_score < 3 or w5_confirm_ok),
                "detail": (
                    f"W5={w5_score}/5 with {'EMA9 and EWO/2-4 confirm' if w5_confirm_ok else 'unconfirmed momentum (suppressed)'}"
                    if (in_w5 and w5_score is not None)
                    else "Not in Wave 5 top window"
                ),
            },
            {
                "label": "SPY Macro Regime (50 DMA > 200 DMA)",
                "passed": spy_50_gt_200,
                "detail": spy_w_detail,
            },
        ]
    else:
        if wave_phase == "wave_2":
            corr_w5_ok = bool(corr_tl_break and (w2_time_ratio is None or w2_time_ratio >= 0.25))
            corr_w5_detail = (
                f"W2 corrective TL broken (ratio {w2_time_ratio:.2f}x)"
                if (corr_tl_break and w2_time_ratio is not None)
                else f"Advisory: watch close > ${corr_tl_price:.2f}"
                if (corr_tl_price and not corr_tl_break)
                else "W2 corrective TL / time check active"
            )
        elif in_w5:
            corr_w5_ok = bool(w5_score is None or w5_score < 3 or w5_confirm_ok)
            corr_w5_detail = (
                f"W5={w5_score}/5 with {'EMA9 and EWO/2-4 confirm' if w5_confirm_ok else 'unconfirmed momentum (suppressed)'}"
                if w5_score is not None
                else "Wave 5 monitoring active"
            )
        else:
            corr_w5_ok = bool((not alt_violation) and (w5_score is None or w5_score < 3 or w5_confirm_ok))
            corr_w5_detail = (
                "Advisory: deep W2 followed by deep W4 (no alternation)"
                if alt_violation
                else f"Phase {wave_phase.replace('_', ' ')} structure healthy"
            )

        spy_d_detail = (
            f"SPY ${spy_c:.2f} {'>=' if spy_above_200 else '<'} 200 DMA ${spy_s200:.2f}"
            if (spy_c is not None and spy_s200 is not None)
            else ("SPY >= 200 DMA (bull market regime)" if spy_above_200 else "SPY < 200 DMA (Daily longs blocked)")
        )
        active_gates = [
            {
                "label": "SPY Market Regime (>= 200 DMA — Required)",
                "passed": spy_above_200,
                "detail": spy_d_detail,
            },
            {
                "label": "1-Bar Buy-Stop Trigger",
                "passed": bool(status == "bullish"),
                "detail": (
                    f"Armed above signal high (${last_bar_high:.2f}); cancels if next bar misses"
                    if status == "bullish"
                    else f"Standing aside ({badge}); arms above high when reaction checks align"
                ),
            },
            {
                "label": "HTF Weekly Alignment (Conviction Booster)",
                "passed": htf_aligned,
                "detail": (
                    "Weekly >= 50 WMA & non-bearish (higher conviction)"
                    if htf_aligned
                    else "Advisory caution: Weekly < 50 WMA or bearish (non-blocking)"
                ),
            },
            {
                "label": "W2 Corrective TL / Strict W5 Confirmation",
                "passed": corr_w5_ok,
                "detail": corr_w5_detail,
            },
        ]

    tgt_txt = f"${target_price:.2f}" if target_price is not None else "next structural high"
    part_txt = f"${partial_15r_price:.2f}" if partial_15r_price is not None else "+1.5R"
    stp_txt = f"${stop_price:.2f}" if stop_price is not None else "prior swing low"

    if status == "bullish" and entry_trigger is not None:
        if is_weekly:
            primary_scenario = (
                f"Break/hold above ${entry_trigger:.2f} targets {part_txt} (33% scale-out), then trails remaining 67% "
                f"via 3.0× ATR uncapped runner (ref {tgt_txt})."
            )
        else:
            primary_scenario = (
                f"Break/hold above ${entry_trigger:.2f} targets {part_txt} (33% scale-out), then trails remaining 67% "
                f"via 2.5× ATR runner toward {tgt_txt}."
            )
        alternate_scenario = (
            f"Weekly close below {stp_txt} invalidates the active {badge} setup."
            if is_weekly
            else f"Unfilled next-bar buy-stop above ${entry_trigger:.2f} cancels setup; close < {stp_txt} invalidates."
        )
    elif action == "TAKE_PROFIT_WARN":
        primary_scenario = (
            f"Correction risk toward support (${levels.support:.2f}) while resistance holds below ${close * 1.05:.2f}."
            if levels.support
            else "Pullback pressure dominates until resistance reclaims on expanding volume."
        )
        alternate_scenario = f"Sustained closes above ${close * 1.05:.2f} negate near-term exhaustion."
    else:
        primary_scenario = (
            f"Trigger arms only above ${entry_trigger:.2f} toward {tgt_txt}."
            if entry_trigger is not None
            else f"Await bullish structural confirmation before targeting {tgt_txt}."
        )
        alternate_scenario = (
            f"Close below {stp_txt} invalidates the current {wave_phase.replace('_', ' ')} hypothesis."
        )

    return {
        "strategy_profile": strategy_profile,
        "action": action,
        "entry_trigger": entry_trigger,
        "entry_rule": entry_rule,
        "stop_price": stop_price,
        "partial_15r_price": partial_15r_price,
        "target_price": target_price,
        "reward_risk_ratio": reward_risk_ratio,
        "exit_rule": exit_rule,
        "active_gates": active_gates,
        "primary_scenario": primary_scenario,
        "alternate_scenario": alternate_scenario,
    }


# ---------------------------------------------------------------------------
# Single-Variant Evaluation Core
# ---------------------------------------------------------------------------

def _w5_confirmed(close: float, ema9: float, divergence: bool, trend_break: bool) -> bool:
    return bool(close < ema9 and (divergence or trend_break))


def _wave_b_confirmed(close: float, ema21: float, spy: dict[str, Any]) -> bool:
    return bool(close < ema21 or not spy.get("above_200d", True))


def _evaluate_variant(
    df: pd.DataFrame,
    timeframe: str,
    sensitivity: str,
    allow_diagonal_overlap: bool,
    ma_hierarchy: dict[str, float | None],
    mtf_bullish_div: bool,
    include_history: bool = True,
    include_backtest: bool = True,
    precomp: dict[str, Any] | None = None,
    htf_state: dict[str, bool] | None = None,
    htf_timeline: dict[str, Any] | None = None,
    spy_state: dict[str, Any] | None = None,
    spy_timeline: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run full enhanced Package 1 analysis for one (sensitivity, allow_diagonal_overlap) pair."""
    if precomp is not None:
        atr_series = precomp["atr"]
        pivots = detect_zigzag_pivots(
            df,
            sensitivity=sensitivity,
            timeframe=timeframe,
            dates=precomp["dates"],
            atr_series=atr_series,
        )
        rsi = precomp["rsi"]
        macd_line = precomp["macd_line"]
        macd_sig = precomp["macd_sig"]
        ema9 = precomp["ema9"]
        ema21 = precomp["ema21"]
        ema50 = precomp["ema50"]
        ema200 = precomp["ema200"]
        ewo_arr = precomp.get("ewo")
        if ewo_arr is None:
            ewo_arr = _compute_ewo_array(df["close"])
        avg_vol20_arr = precomp.get("avg_vol20")
        if avg_vol20_arr is None:
            avg_vol20_arr = df["volume"].rolling(20, min_periods=5).mean().shift(1).to_numpy(dtype=float)
    else:
        atr_series = compute_atr(df, 14)
        pivots = detect_zigzag_pivots(df, sensitivity=sensitivity, timeframe=timeframe, atr_series=atr_series)
        rsi = compute_rsi(df["close"], 14)
        macd_line, macd_sig, _ = compute_macd(df["close"])
        ema9 = compute_ema(df["close"], 9)
        ema21 = compute_ema(df["close"], 21)
        ema50 = compute_ema(df["close"], 50)
        ema200 = compute_ema(df["close"], 200)
        ewo_arr = _compute_ewo_array(df["close"])
        avg_vol20_arr = df["volume"].rolling(20, min_periods=5).mean().shift(1).to_numpy(dtype=float)

    eff_spy = spy_state
    if eff_spy is None:
        eff_spy = spy_state_as_of(spy_timeline, df.index[-1].strftime("%Y-%m-%d")) if spy_timeline else {}
    close = float(df["close"].iloc[-1])
    closes_arr = df["close"].to_numpy(dtype=float)
    highs_arr = df["high"].to_numpy(dtype=float)
    vols_arr = df["volume"].to_numpy(dtype=float)
    end_idx = len(df) - 1
    avg_v20_val = (
        float(avg_vol20_arr[-1])
        if (len(avg_vol20_arr) > 0 and not np.isnan(avg_vol20_arr[-1]))
        else (float(np.mean(vols_arr[max(0, end_idx - 20) : end_idx])) if end_idx > 0 else 1.0)
    )
    avg_v20_val = max(avg_v20_val, 1.0)
    vol_ratio = float(vols_arr[-1]) / avg_v20_val if len(vols_arr) > 0 else 1.0
    vol3_max_ratio = float(np.max(vols_arr[max(0, end_idx - 2) : end_idx + 1])) / avg_v20_val if len(vols_arr) > 0 else 1.0

    last_ema9 = float(ema9.iloc[-1])
    last_ema21 = float(ema21.iloc[-1])
    macd_bullish_cross = bool(
        len(macd_line) >= 5
        and macd_line.iloc[-1] > macd_sig.iloc[-1]
        and any(macd_line.iloc[-k] <= macd_sig.iloc[-k] for k in range(2, 6))
    ) or bool(
        len(macd_line) >= 2
        and macd_line.iloc[-1] > macd_sig.iloc[-1]
        and macd_line.iloc[-1] > macd_line.iloc[-2]
    )

    # Default swing scale determination
    recent_low = float(df["low"].tail(180).min())
    recent_high = float(df["high"].tail(180).max())
    use_log = should_use_log_scale(timeframe, recent_low, recent_high)
    scale_mode = "log" if use_log else "linear"

    # Identify Wave Structure from trailing pivots
    labeled_pivots: list[tuple[Pivot, str]] = []
    wave_phase = "wave_3"
    correction_type: str | None = None
    alternation_note: str | None = None
    wxy_alert = False
    deep_w2_warning = False
    extended_w3_note = False

    w1_start: Pivot | None = None
    w1_top: Pivot | None = None
    w2_low: Pivot | None = None
    w3_top: Pivot | None = None
    w4_low: Pivot | None = None
    w5_top: Pivot | None = None

    # Search trailing pivots for best bullish impulse, W-X-Y complex correction, or active A-B-C
    best_wave_count = 0
    if len(pivots) >= 6:
        tail6 = pivots[-6:]
        # Case 1: Bullish 0-1-2-3-4-5 (or early bounce off Wave 4 -> wave_4)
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
        # Case 2: Wave 1 followed by valid 3-wave A-B-C Wave 2 pullback + bounce (0-1-A-B-2(C)-bounce)
        # Strictly requires A_low > W0_low AND C_low > W0_low so stale pre-bottom lows are never anchored!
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
        # Case 3: Descending 6-pivot Complex W-X-Y Correction (High -> A -> B -> C -> X -> lower Y)
        # Echo Analysis Rule 1.4: A-B-C completes, bounces (X), and rolls over to a new low (Y < C)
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
            best_wave_count = -4  # Complex W-X-Y
            wxy_alert = True
            labeled_pivots = [
                (tail6[0], "0"),
                (tail6[1], "A"),
                (tail6[2], "B"),
                (tail6[3], "W (C)"),
                (tail6[4], "X"),
                (tail6[5], "Y"),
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
                (w1_start, "0"),
                (w1_top, "1"),
                (tail5[2], "A"),
                (tail5[3], "B"),
                (tail5[4], "2 (C)"),
            ]

    if best_wave_count == 0 and len(pivots) >= 4:
        tail4 = pivots[-4:]
        # Bullish 0-1-2-3 OR active bounce off Wave 2 low (0-1-2-bounce)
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
        # High -> Low -> High -> Low: distinguish true Wave C (making/testing lower low)
        # from a fresh higher-low 0-1-2 reversal attempt off a cycle low!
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
                    (w1_start, "0"),
                    (w1_top, "1"),
                    (tail4[1], "A"),
                    (tail4[2], "B"),
                    (tail4[3], "2 (C)"),
                ]
            elif (
                tail4[3].price > tail4[1].price * 1.05
                and (tail4[2].price / max(tail4[1].price, 1e-9) - 1.0) >= 0.20
            ):
                # Higher low holding well above cycle bottom after >=20% Wave 1 rally -> developing 0-1-2
                w1_start = tail4[1]
                w1_top = tail4[2]
                w2_low = tail4[3]
                best_wave_count = 2
                labeled_pivots = [(w1_start, "0"), (w1_top, "1"), (w2_low, "2")]
            else:
                best_wave_count = -3  # True bearish A-B-C Wave C
                labeled_pivots = [
                    (tail4[0], "0"),
                    (tail4[1], "A"),
                    (tail4[2], "B"),
                    (tail4[3], "C"),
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
                best_wave_count = -2  # True Wave B counter-trend bounce after meaningful Wave A decline
                labeled_pivots = [(tail3[0], "0"), (tail3[1], "A"), (tail3[2], "B")]
            else:
                # Shallow dip or decisive breakout above prior peak -> fresh Wave 1 impulse off tail3[1] low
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

    # Assign labels for impulse counts if not already set
    if not labeled_pivots:
        if best_wave_count == 5 and all([w1_start, w1_top, w2_low, w3_top, w4_low, w5_top]):
            labeled_pivots = [
                (w1_start, "0"), (w1_top, "1"), (w2_low, "2"),
                (w3_top, "3"), (w4_low, "4"), (w5_top, "5"),
            ]
        elif best_wave_count == 4 and all([w1_start, w1_top, w2_low, w3_top, w4_low]):
            labeled_pivots = [
                (w1_start, "0"), (w1_top, "1"), (w2_low, "2"), (w3_top, "3"), (w4_low, "4"),
            ]
        elif best_wave_count == 3 and all([w1_start, w1_top, w2_low, w3_top]):
            labeled_pivots = [
                (w1_start, "0"), (w1_top, "1"), (w2_low, "2"), (w3_top, "3"),
            ]
        elif best_wave_count == 2 and all([w1_start, w1_top, w2_low]):
            labeled_pivots = [(w1_start, "0"), (w1_top, "1"), (w2_low, "2")]

    # Check if an older impulse is actually in a Wave 2 A-B-C pullback right now
    if best_wave_count == 2 and w1_start and w1_top and w2_low:
        use_log = should_use_log_scale(timeframe, w1_start.price, w1_top.price)
        scale_mode = "log" if use_log else "linear"

    # Hard Impulse Rules
    w2_rule_ok = True
    w2_rule_detail = "No active Wave 2 retracement to invalidate"
    w3_rule_ok = True
    w3_rule_detail = "Wave 3 length check pending impulse completion"
    w4_rule_ok = True
    w4_rule_detail = "Wave 4 overlap check pending Wave 4 formation"

    if w1_start and w1_top and w2_low:
        # Close-based invalidation rule: candle close below W1 start invalidates W2
        w2_slice = df["close"].iloc[w1_top.idx :]
        min_w2_close = float(w2_slice.min()) if not w2_slice.empty else w2_low.price
        w2_retrace = fib_retrace_ratio(w1_start.price, w1_top.price, w2_low.price, use_log)
        w2_rule_ok = min_w2_close >= w1_start.price
        if w2_retrace >= 0.85 and w2_rule_ok:
            deep_w2_warning = True
            w2_rule_detail = f"Deep W2 ({w2_retrace*100:.1f}% retrace near 0.886) — Low Conviction / Weak Impulse"
        else:
            w2_rule_detail = f"W2 retrace {w2_retrace*100:.1f}% (min close ${min_w2_close:.2f} vs W1 start ${w1_start.price:.2f})"

        # Alternation guideline
        if w2_retrace >= 0.55:
            alternation_note = "Alternation: Deep/sharp Wave 2 -> expect shallow/sideways Wave 4 (Flat or Triangle)."
        else:
            alternation_note = "Alternation: Shallow Wave 2 -> expect deeper/sharper Wave 4 pullback."

    if w1_start and w1_top and w2_low and w3_top:
        len1 = wave_magnitude(w1_start.price, w1_top.price, use_log)
        len3 = wave_magnitude(w2_low.price, w3_top.price, use_log)
        if w4_low and w5_top:
            len5 = wave_magnitude(w4_low.price, w5_top.price, use_log)
            w3_rule_ok = not (len3 < len1 and len3 < len5)
            w3_rule_detail = f"Wave magnitudes ({scale_mode}): W1={len1:.2f}, W3={len3:.2f}, W5={len5:.2f}"
        else:
            w3_rule_ok = len3 >= len1 * 0.85
            w3_ext_ratio = (len3 / len1) if len1 > 1e-9 else 0.0
            if w3_ext_ratio >= 2.0:
                extended_w3_note = True
            w3_rule_detail = f"W3/W1 ratio = {w3_ext_ratio:.2f}x" + (" (Extended >2.0x — Verify wave degree)" if extended_w3_note else "")

    if w1_top and w4_low:
        w4_close_min = float(df["close"].iloc[w3_top.idx :].min()) if w3_top else w4_low.price
        overlapped = w4_close_min < w1_top.price
        if overlapped and allow_diagonal_overlap:
            w4_rule_ok = True
            w4_rule_detail = f"Diagonal overlap allowed (W4 close ${w4_close_min:.2f} vs W1 high ${w1_top.price:.2f})"
        else:
            w4_rule_ok = not overlapped
            w4_rule_detail = (
                f"W4 holding above W1 high (${w4_close_min:.2f} >= ${w1_top.price:.2f})"
                if w4_rule_ok
                else f"W4 closed below W1 high (${w4_close_min:.2f} < ${w1_top.price:.2f})"
            )

    # Strategy Quality Signals (validated on 211-ticker / 20Y out-of-sample benchmark)
    w2_retrace_val: float | None = None
    w2_time_ratio: float | None = None
    w4_retrace_val: float | None = None
    alt_violation = False
    ewo_w3_peak_ok = True
    ewo_w4_reset_ok = True
    ewo_w5_div = False
    tl_24_broken = False
    corr_tl_break = False
    corr_tl_price: float | None = None
    w3_por = False
    por_inv: float | None = None
    por_tgt_1272: float | None = None
    por_tgt_1618: float | None = None

    if w1_start and w1_top and w2_low:
        w2_retrace_val = fib_retrace_ratio(w1_start.price, w1_top.price, w2_low.price, use_log)
        w2_time_ratio = (end_idx - w1_top.idx) / max(1, w1_top.idx - w1_start.idx)

    if w1_start and w1_top and w2_low and w3_top:
        w1_ewo = _nanmax(ewo_arr[w1_start.idx : w1_top.idx + 1])
        w3_ewo = _nanmax(ewo_arr[w2_low.idx : w3_top.idx + 1])
        if w1_ewo is not None and w3_ewo is not None:
            ewo_w3_peak_ok = w3_ewo > w1_ewo
        if w3_ewo is not None:
            w4_ewo_min = _nanmin(ewo_arr[w3_top.idx : end_idx + 1])
            if w4_ewo_min is not None:
                ewo_w4_reset_ok = w4_ewo_min <= max(0.0, 0.35 * w3_ewo)

        if w4_low:
            w4_retrace_val = fib_retrace_ratio(w2_low.price, w3_top.price, w4_low.price, use_log)
            if w2_retrace_val is not None and w2_retrace_val >= 0.55 and w4_retrace_val > 0.52:
                alt_violation = True
            if best_wave_count == 5 and w5_top:
                if w5_top.price >= w3_top.price * 0.98:
                    w5_ewo = _nanmax(ewo_arr[w4_low.idx : end_idx + 1])
                    if w3_ewo is not None and w5_ewo is not None and w3_ewo > 0:
                        ewo_w5_div = w5_ewo < w3_ewo * 0.90
                if w4_low.idx > w2_low.idx and w2_low.price > 0 and w4_low.price > 0:
                    slope_24 = (math.log(w4_low.price) - math.log(w2_low.price)) / (w4_low.idx - w2_low.idx)
                    proj_24 = math.exp(math.log(w2_low.price) + slope_24 * (end_idx - w2_low.idx))
                    tl_24_broken = close < proj_24

    if best_wave_count == 2 and w1_start and w1_top and w2_low:
        if len(labeled_pivots) >= 5 and labeled_pivots[3][1] == "B":
            b_price = float(labeled_pivots[3][0].price)
            corr_tl_price = round(b_price, 2)
            if close > b_price:
                corr_tl_break = True
        else:
            hi_start = w1_top.idx + 2
            hi_end = end_idx - 1
            if hi_end > hi_start:
                k_hi = max(range(hi_start, hi_end), key=lambda k: float(highs_arr[k]))
                h_val = float(highs_arr[k_hi])
                if h_val < w1_top.price and k_hi > w1_top.idx:
                    slope = (h_val - w1_top.price) / (k_hi - w1_top.idx)
                    tl_p = w1_top.price + slope * (end_idx - w1_top.idx)
                    corr_tl_price = round(tl_p, 2)
                    if close > tl_p:
                        corr_tl_break = True

    if timeframe == "weekly" and best_wave_count in (2, 3) and w1_start and w1_top and w2_low:
        fresh_w3 = (best_wave_count == 2) or (w3_top is not None and (end_idx - w3_top.idx) <= 2)
        min_c_since_w1 = float(np.min(closes_arr[w1_top.idx :])) if w1_top.idx < len(closes_arr) else w2_low.price
        prev_close_1 = float(closes_arr[max(0, end_idx - 1)])
        if (
            fresh_w3
            and w2_low.price > w1_start.price
            and w2_retrace_val is not None
            and 0.25 <= w2_retrace_val <= 0.82
            and min_c_since_w1 >= w1_start.price
            and w1_top.price < close <= w1_top.price * 1.12
            and prev_close_1 <= w1_top.price * 1.01
            and (vol_ratio >= 1.20 or vol3_max_ratio >= 1.25)
        ):
            w3_por = True
            por_inv = round(float(w2_low.price), 2)
            por_tgt_1272 = round(float(fib_extension(w1_start.price, w1_top.price, w2_low.price, 1.272, use_log)), 2)
            por_tgt_1618 = round(float(fib_extension(w1_start.price, w1_top.price, w2_low.price, 1.618, use_log)), 2)

    # Determine active Wave Phase, Zones, Targets, Invalidation
    zones: list[dict[str, Any]] = []
    price_lines: list[dict[str, Any]] = []
    levels = Levels()
    fib_stacking = False
    is_three_wave_pullback = False

    if best_wave_count == 5 and w1_start and w1_top and w2_low and w3_top and w4_low and w5_top:
        wave_phase = "wave_5"
        # Wave 5 Dual-Method Target Confluence (1.2)
        method_a = fib_extension(w1_start.price, w1_top.price, w2_low.price, 2.618, use_log)
        method_b_lo = fib_extension(w1_start.price, w3_top.price, w4_low.price, 0.618, use_log)
        method_b_hi = fib_extension(w1_start.price, w3_top.price, w4_low.price, 1.0, use_log)
        method_b_ext = fib_extension(w1_start.price, w3_top.price, w4_low.price, 1.414, use_log)

        # Highlight Confluence Zone when Method A and Method B land near each other
        if method_b_lo * 0.88 <= method_a <= method_b_hi * 1.12:
            fib_stacking = True
            z_lo = round(min(method_a, method_b_lo), 2)
            z_hi = round(max(method_a, method_b_hi), 2)
            zones.append({
                "label": f"W5 Dual-Method Confluence (${z_lo:.2f}–${z_hi:.2f})",
                "low": z_lo,
                "high": z_hi,
                "color": "rgba(245, 158, 11, 0.18)",
                "borderColor": "rgba(245, 158, 11, 0.65)",
                "kind": "target",
            })
        else:
            zones.append({
                "label": "W5 Target (Method B 0.618–1.0)",
                "low": round(min(method_b_lo, method_b_hi), 2),
                "high": round(max(method_b_lo, method_b_hi), 2),
                "color": "rgba(245, 158, 11, 0.14)",
                "borderColor": "rgba(245, 158, 11, 0.55)",
                "kind": "target",
            })
            price_lines.append({
                "price": round(method_a, 2),
                "title": "W5 Method A (2.618)",
                "color": "#f59e0b",
                "lineStyle": "dotted",
            })
        levels = Levels(
            target=round(method_b_hi, 2),
            target_zone=[round(min(method_b_lo, method_b_hi), 2), round(max(method_b_hi, method_a), 2)],
            support=round(w4_low.price, 2),
            support_zone=[round(w4_low.price * 0.98, 2), round(w4_low.price * 1.02, 2)],
            invalidation=round(w4_low.price, 2),
            invalidation_basis="close",
        )
        _ = method_b_ext

    elif best_wave_count == 4 and w1_start and w1_top and w2_low and w3_top and w4_low:
        wave_phase = "wave_4"
        is_three_wave_pullback = True
        w4_382 = fib_retracement(w2_low.price, w3_top.price, 0.382, use_log)
        w4_500 = fib_retracement(w2_low.price, w3_top.price, 0.50, use_log)
        w5_lo = fib_extension(w1_start.price, w3_top.price, w4_low.price, 0.618, use_log)
        w5_hi = fib_extension(w1_start.price, w3_top.price, w4_low.price, 1.0, use_log)
        w5_a = fib_extension(w1_start.price, w1_top.price, w2_low.price, 2.618, use_log)
        if w5_lo * 0.88 <= w5_a <= w5_hi * 1.12:
            fib_stacking = True

        # Classify W4 correction if sub-pivots exist
        correction_type = "Flat / Shallow Pullback (Wave 4)"
        zones.append({
            "label": "W4 Sweet Spot (0.382–0.50)",
            "low": round(min(w4_500, w4_382), 2),
            "high": round(max(w4_500, w4_382), 2),
            "color": "rgba(16, 185, 129, 0.14)",
            "borderColor": "rgba(16, 185, 129, 0.55)",
            "kind": "support",
        })
        zones.append({
            "label": "W5 Target Zone (0.618–1.0)",
            "low": round(min(w5_lo, w5_hi), 2),
            "high": round(max(w5_lo, w5_hi), 2),
            "color": "rgba(56, 189, 248, 0.13)",
            "borderColor": "rgba(56, 189, 248, 0.55)",
            "kind": "target",
        })
        levels = Levels(
            target=round(w5_hi, 2),
            target_zone=[round(w5_lo, 2), round(w5_hi, 2)],
            support=round(w4_500, 2),
            support_zone=[round(min(w4_500, w4_382), 2), round(max(w4_500, w4_382), 2)],
            invalidation=round(w1_top.price if not allow_diagonal_overlap else w2_low.price, 2),
            invalidation_basis="close",
        )

    elif best_wave_count == 3 and w1_start and w1_top and w2_low and w3_top:
        wave_phase = "wave_3"
        w3_1272 = fib_extension(w1_start.price, w1_top.price, w2_low.price, 1.272, use_log)
        w3_1618 = fib_extension(w1_start.price, w1_top.price, w2_low.price, 1.618, use_log)
        w3_2618 = fib_extension(w1_start.price, w1_top.price, w2_low.price, 2.618, use_log)
        zones.append({
            "label": "W3 Primary Target (1.272–1.618)",
            "low": round(min(w3_1272, w3_1618), 2),
            "high": round(max(w3_1272, w3_1618), 2),
            "color": "rgba(16, 185, 129, 0.14)",
            "borderColor": "rgba(16, 185, 129, 0.55)",
            "kind": "target",
        })
        if close >= w3_1618 * 0.95:
            zones.append({
                "label": "W3 Extended Zone (1.618–2.618)",
                "low": round(w3_1618, 2),
                "high": round(w3_2618, 2),
                "color": "rgba(56, 189, 248, 0.12)",
                "borderColor": "rgba(56, 189, 248, 0.45)",
                "kind": "target",
            })
        levels = Levels(
            target=round(w3_1618, 2),
            target_zone=[round(w3_1272, 2), round(w3_1618, 2)],
            support=round(w1_top.price, 2),
            support_zone=[round(w2_low.price, 2), round(w1_top.price, 2)],
            invalidation=round(w2_low.price, 2),
            invalidation_basis="close",
        )

    elif best_wave_count == 2 and w1_start and w1_top and w2_low:
        wave_phase = "wave_2"
        # Detect whether W2 unfolded in 3 waves (A-B-C)
        is_three_wave_pullback = len(labeled_pivots) >= 5 or (
            w2_low.idx - w1_top.idx >= 12
        )
        w2_500 = fib_retracement(w1_start.price, w1_top.price, 0.50, use_log)
        w2_618 = fib_retracement(w1_start.price, w1_top.price, 0.618, use_log)
        w2_786 = fib_retracement(w1_start.price, w1_top.price, 0.786, use_log)
        w2_886 = fib_retracement(w1_start.price, w1_top.price, 0.886, use_log)
        w3_1618 = fib_extension(w1_start.price, w1_top.price, w2_low.price, 1.618, use_log)
        w3_1272 = fib_extension(w1_start.price, w1_top.price, w2_low.price, 1.272, use_log)

        if len(labeled_pivots) >= 5:
            # Labeled as 0, 1, A, B, 2(C)
            a_piv, b_piv = labeled_pivots[2][0], labeled_pivots[3][0]
            correction_type, c_zone, _ = _classify_abc_correction(
                w1_top.price, a_piv.price, b_piv.price, w2_low.price, use_log, pivots
            )
            # Check Fib + Fib stacking: does C=1.0A land inside W2 0.618-0.786?
            c_100 = fib_extension(w1_top.price, a_piv.price, b_piv.price, 1.0, use_log)
            if w2_786 * 0.93 <= c_100 <= w2_618 * 1.07:
                fib_stacking = True
            _ = c_zone
        else:
            correction_type = "Zigzag (5-3-5) — Wave 2 Pullback"

        zones.append({
            "label": "W2 Sweet Spot (0.618–0.786)",
            "low": round(min(w2_786, w2_618), 2),
            "high": round(max(w2_786, w2_618), 2),
            "color": "rgba(16, 185, 129, 0.16)",
            "borderColor": "rgba(16, 185, 129, 0.65)",
            "kind": "support",
        })
        zones.append({
            "label": "W3 Target (1.272–1.618 Ext)",
            "low": round(min(w3_1272, w3_1618), 2),
            "high": round(max(w3_1272, w3_1618), 2),
            "color": "rgba(56, 189, 248, 0.13)",
            "borderColor": "rgba(56, 189, 248, 0.55)",
            "kind": "target",
        })
        if deep_w2_warning:
            price_lines.append({
                "price": round(w2_886, 2),
                "title": "0.886 Deep Warning",
                "color": "#f59e0b",
                "lineStyle": "dotted",
            })
        levels = Levels(
            target=round(w3_1618, 2),
            target_zone=[round(w3_1272, 2), round(w3_1618, 2)],
            support=round(w2_618, 2),
            support_zone=[round(min(w2_786, w2_618), 2), round(max(w2_500, w2_618), 2)],
            invalidation=round(w1_start.price, 2),
            invalidation_basis="close",
        )

    elif best_wave_count == -2 and len(labeled_pivots) >= 3:
        wave_phase = "wave_b"
        p0, pa, pb = labeled_pivots[0][0], labeled_pivots[1][0], labeled_pivots[2][0]
        b_50 = fib_retracement(pa.price, p0.price, 0.50, use_log)
        b_786 = fib_retracement(pa.price, p0.price, 0.214, use_log)  # 78.6% up from A toward 0
        c_100 = fib_extension(p0.price, pa.price, pb.price, 1.0, use_log)
        correction_type = "Wave B Counter-Trend Bounce (A–B in progress)"
        zones.append({
            "label": "Wave B Resistance (0.50–0.786 of A)",
            "low": round(min(b_50, b_786), 2),
            "high": round(max(b_50, b_786), 2),
            "color": "rgba(245, 158, 11, 0.16)",
            "borderColor": "rgba(245, 158, 11, 0.65)",
            "kind": "target",
        })
        levels = Levels(
            target=round(max(b_50, b_786), 2),
            target_zone=[round(min(b_50, b_786), 2), round(max(b_50, b_786), 2)],
            support=round(pa.price, 2),
            support_zone=[round(c_100, 2), round(pa.price, 2)],
            invalidation=round(p0.price, 2),
            invalidation_basis="close",
        )

    elif best_wave_count == -4 and len(labeled_pivots) >= 6:
        wave_phase = "complex_wxy"
        wxy_alert = True
        is_three_wave_pullback = False
        _, _, pb, pw, px, py = [lp[0] for lp in labeled_pivots[:6]]
        correction_type = "Complex Correction (W–X–Y) — Lower Highs & Lower Lows"
        y_lo = round(min(py.price, pw.price) * 0.96, 2)
        y_hi = round(max(py.price, pw.price), 2)
        zones.append({
            "label": "W–X–Y Base Test Zone (Avoid Forcing W1)",
            "low": y_lo,
            "high": y_hi,
            "color": "rgba(239, 68, 68, 0.13)",
            "borderColor": "rgba(239, 68, 68, 0.55)",
            "kind": "support",
        })
        zones.append({
            "label": "X-Wave Reclaim Resistance",
            "low": round(px.price * 0.96, 2),
            "high": round(px.price * 1.04, 2),
            "color": "rgba(245, 158, 11, 0.14)",
            "borderColor": "rgba(245, 158, 11, 0.55)",
            "kind": "target",
        })
        levels = Levels(
            target=round(px.price, 2),
            target_zone=[round(px.price, 2), round(pb.price, 2)],
            support=round(py.price, 2),
            support_zone=[y_lo, y_hi],
            invalidation=round(py.price, 2),
            invalidation_basis="close",
        )

    elif best_wave_count == -3 and len(labeled_pivots) >= 4:
        wave_phase = "wave_c"
        is_three_wave_pullback = True
        p0, pa, pb, pc = [lp[0] for lp in labeled_pivots[:4]]
        correction_type, c_zone, _ = _classify_abc_correction(
            p0.price, pa.price, pb.price, pc.price, use_log, pivots
        )
        # Complex W-X-Y detection: if price already completed C, bounced, and rolled to new low
        if close < pc.price * 0.97 and len(df) - 1 - pc.idx > 10:
            wxy_alert = True
            wave_phase = "complex_wxy"
            correction_type = "Possible Complex W–X–Y Correction"
        zones.append({
            "label": "Wave C Completion Zone (0.618–1.0 of A)",
            "low": c_zone[0],
            "high": c_zone[1],
            "color": "rgba(16, 185, 129, 0.14)",
            "borderColor": "rgba(16, 185, 129, 0.55)",
            "kind": "support",
        })
        levels = Levels(
            target=round(pb.price, 2),
            target_zone=[round(pb.price * 0.96, 2), round(p0.price, 2)],
            support=c_zone[0],
            support_zone=c_zone,
            invalidation=round(c_zone[0] * 0.94, 2),
            invalidation_basis="close",
        )
    else:
        wave_phase = "wave_3" if close >= float(ema50.iloc[-1]) else "wave_c"
        levels = Levels(
            target=round(recent_high, 2),
            support=round(recent_low, 2),
            invalidation=round(recent_low * 0.97, 2),
            invalidation_basis="close",
        )

    # Always render dashed red close-based Invalidation Line
    if levels.invalidation is not None:
        price_lines.append({
            "price": round(levels.invalidation, 2),
            "title": "Invalidation (Close)",
            "color": "#ef4444",
            "lineStyle": "dashed",
        })

    # 1.3 Support Hierarchy & Confluence Check (>= 2 independent reasons)
    support_anchor = levels.support or close
    ma_reclaimed, ma_failed, ma_detail, near_mas = _detect_ma_flip_or_reclaim(
        df, ma_hierarchy, support_anchor=support_anchor
    )
    touch_count = _count_structural_touches(pivots, support_anchor)
    confluence_reasons: list[str] = []
    if fib_stacking:
        confluence_reasons.append("Fib + Fib stacking")
    if near_mas:
        confluence_reasons.append(f"Major MA ({near_mas[0][0]} @ ${near_mas[0][1]:.2f})")
    if touch_count >= 2:
        confluence_reasons.append(f"Prior structural support ({touch_count} touches)")
    if levels.support_zone and levels.support_zone[0] * 0.94 <= close <= levels.support_zone[1] * 1.12:
        confluence_reasons.append("Primary Fib retracement zone")
    high_prob_confluence = len(set(confluence_reasons)) >= 2

    # 1.5 A. Entry Reaction Scorecard (5 checks)
    bullish_candle, candle_detail = _detect_bullish_candle(df)
    vol_sig, vol_detail = _detect_volume_signature(df)
    rsi_bull_div, rsi_oversold, rsi_detail = _detect_rsi_bullish_divergence(df, rsi)
    if rsi_bull_div and mtf_bullish_div:
        rsi_detail += " + MTF (Daily & Weekly) Confirmed"
    ema_reclaim = close > last_ema9 and close > last_ema21
    momentum_reclaim = ema_reclaim or macd_bullish_cross
    mom_detail = (
        f"Close ${close:.2f} vs 9 EMA (${last_ema9:.2f}) / 21 EMA (${last_ema21:.2f}); "
        + ("MACD bullish" if macd_bullish_cross else "MACD neutral")
    )

    entry_items = [
        RuleCheck(label="Bullish Candle (Hammer / Engulfing)", passed=bullish_candle, detail=candle_detail),
        RuleCheck(label="Volume Signature (Dry-up + Expand or Climax)", passed=vol_sig, detail=vol_detail),
        RuleCheck(label="RSI(14) Bullish Divergence (Not Oversold Alone)", passed=rsi_bull_div, detail=rsi_detail),
        RuleCheck(label="Momentum / Short-Term MA Reclaim (9/21 EMA or MACD)", passed=momentum_reclaim, detail=mom_detail),
        RuleCheck(label="Major MA Reclaim / Break & Retest (50/200 MA)", passed=ma_reclaimed and not ma_failed, detail=ma_detail),
    ]
    entry_score = sum(1 for r in entry_items if r.passed)
    entry_scorecard = Scorecard(
        title="Entry Reaction Scorecard",
        score=entry_score,
        total=len(entry_items),
        threshold_alert=(
            "Starter Entry Eligible (>= 2 reaction signs)" if entry_score >= 2 and wave_phase in ("wave_2", "wave_4", "wave_c")
            else ("Wait for reaction — do not buy level blind" if wave_phase in ("wave_2", "wave_4", "wave_c") else None)
        ),
        items=entry_items,
    )

    # Strictly causal trend regime flags from point-in-time primary 50/200 SMA
    primary_50 = ma_hierarchy.get("sma_50_w") if timeframe == "weekly" else ma_hierarchy.get("sma_50_d")
    primary_200 = ma_hierarchy.get("sma_200_w") if timeframe == "weekly" else ma_hierarchy.get("sma_200_d")
    below_primary_50 = bool(primary_50 is not None and close < primary_50)
    below_primary_200 = bool(primary_200 is not None and close < primary_200)
    confirmed_downtrend = below_primary_200 and below_primary_50
    w2_trend_blocked = confirmed_downtrend
    w4_trend_blocked = confirmed_downtrend if timeframe == "weekly" else below_primary_200

    if timeframe == "daily":
        if htf_state is not None:
            eff_htf = htf_state
        elif htf_timeline is not None and htf_timeline.get("latest"):
            eff_htf = htf_timeline["latest"]
        else:
            w50 = ma_hierarchy.get("sma_50_w")
            eff_htf = {"above_50wma": bool(w50 is None or close >= w50), "weekly_bearish": False}
    else:
        eff_htf = {"above_50wma": not below_primary_50, "weekly_bearish": False}
    w5_confirm_ok = _w5_confirmed(close, last_ema9, ewo_w5_div, tl_24_broken)
    w5_score_val: int | None = None

    # 1.5 B. A+ High-Conviction Setup Detector (all 4 pillars must align)
    pullback_vol_falling = bool(
        len(df) >= 35
        and float(df["volume"].tail(20).iloc[:-3].mean()) < float(df["volume"].tail(60).iloc[:35].mean()) * 1.05
    )
    in_w2_sweet = bool(
        wave_phase == "wave_2"
        and w1_start
        and w1_top
        and w2_low
        and 0.58 <= fib_retrace_ratio(w1_start.price, w1_top.price, w2_low.price, use_log) <= 0.82
    )
    has_major_ma = any(lbl in ("200 WMA", "200 DMA", "50 WMA", "50 DMA") for lbl, _, _ in near_mas)
    aplus_items = [
        RuleCheck(
            label="Wave 2 Pullback (3-Wave or Contracting Volume)",
            passed=(is_three_wave_pullback or pullback_vol_falling) and wave_phase == "wave_2",
            detail=(
                "A-B-C pullback structure" if is_three_wave_pullback
                else ("Contracting pullback volume" if pullback_vol_falling else "Not in contracting W2 pullback")
            ),
        ),
        RuleCheck(
            label="0.618–0.786 Fib + Confluence (Major MA or >= 2 Factors)",
            passed=in_w2_sweet and (has_major_ma or high_prob_confluence),
            detail=f"W2 sweet spot={'Yes' if in_w2_sweet else 'No'}, Confluence={'Yes' if (has_major_ma or high_prob_confluence) else 'No'}",
        ),
        RuleCheck(
            label="Volume Confirmation + Strong Reaction (>= 3/5 Signs)",
            passed=vol_sig and entry_score >= 3,
            detail=f"Vol={'Yes' if vol_sig else 'No'}, {entry_score}/5 Entry Reaction checks confirmed",
        ),
        RuleCheck(
            label="Primary Trend Intact + Momentum Reclaim",
            passed=(not w2_trend_blocked) and momentum_reclaim,
            detail=f"Trend intact={'Yes' if not w2_trend_blocked else 'No'}, Momentum={'Yes' if momentum_reclaim else 'No'}",
        ),
    ]
    a_plus_score = sum(1 for r in aplus_items if r.passed)
    a_plus_setup = (
        (a_plus_score == 4)
        and w2_rule_ok
        and (not ma_failed)
        and (not deep_w2_warning)
    )

    # 1.5 C. Wave 5 Exhaustion Scorecard (5 checks; >=3/5 AND EMA9 and EWO/2-4 confirm triggers warning)
    w5_scorecard: Scorecard | None = None
    w5_exhaustion_triggered = False
    if wave_phase == "wave_5" and w3_top and w5_top and w2_low and w4_low and w1_start and w1_top:
        bear_rsi_div, bear_rsi_detail = _detect_rsi_bearish_divergence(df, rsi, w3_top.idx, w5_top.idx)

        w3_vol = float(df["volume"].iloc[w2_low.idx : w3_top.idx + 1].mean())
        w5_vol = float(df["volume"].iloc[w4_low.idx : w5_top.idx + 1].mean())
        last_bar = df.iloc[-1]
        avg_v20 = max(
            float(df["volume"].tail(21).iloc[:-1].mean()) if len(df) > 21 else w5_vol,
            1.0,
        )
        vol_div = (w5_vol < w3_vol * 0.90) or (float(last_bar["volume"]) > avg_v20 * 2.2)
        vol_div_detail = f"W5 avg vol {w5_vol:,.0f} vs W3 {w3_vol:,.0f} (last bar {float(last_bar['volume'])/avg_v20:.1f}x)"

        method_b_lo = fib_extension(w1_start.price, w3_top.price, w4_low.price, 0.618, use_log)
        method_a = fib_extension(w1_start.price, w1_top.price, w2_low.price, 2.618, use_log)
        fib_target_hit = float(df["high"].tail(8).max()) >= min(method_b_lo, method_a) * 0.96
        fib_hit_detail = f"High ${float(df['high'].tail(8).max()):.2f} vs W5 target floor ${min(method_b_lo, method_a):.2f}"

        o, h, lo, c, v = (
            float(last_bar["open"]), float(last_bar["high"]), float(last_bar["low"]),
            float(last_bar["close"]), float(last_bar["volume"]),
        )
        rng = max(h - lo, 1e-9)
        upper_wick = h - max(o, c)
        heavy_rejection = (v > avg_v20 * 1.45) and ((upper_wick / rng >= 0.42) or (c < o and (o - c) / rng >= 0.45))
        rej_detail = f"Upper wick {upper_wick/rng*100:.0f}% of range on {v/avg_v20:.1f}x vol"

        # Ending Diagonal / Rising Wedge heuristic
        ending_diag = (w4_low.price < w1_top.price * 1.05) or (close < last_ema9 and close < float(df["high"].tail(10).max()) * 0.94)
        diag_detail = "Wedge/momentum break or overlapping diagonal structure" if ending_diag else "No rising wedge break detected"

        w5_items = [
            RuleCheck(label="Bearish RSI Divergence vs Wave 3", passed=bear_rsi_div, detail=bear_rsi_detail),
            RuleCheck(label="Volume Divergence (Lower than W3 or Buying Climax)", passed=vol_div, detail=vol_div_detail),
            RuleCheck(label="Fib Target Zone Reached (Method A / Method B)", passed=fib_target_hit, detail=fib_hit_detail),
            RuleCheck(label="Heavy-Volume Rejection Candle", passed=heavy_rejection, detail=rej_detail),
            RuleCheck(label="Ending Diagonal / Rising Wedge Break", passed=ending_diag, detail=diag_detail),
        ]
        w5_score_val = sum(1 for r in w5_items if r.passed)
        w5_exhaustion_triggered = (w5_score_val >= 3) and w5_confirm_ok
        w5_scorecard = Scorecard(
            title="Wave 5 Exhaustion Scorecard",
            score=w5_score_val,
            total=len(w5_items),
            threshold_alert="Wave 5 Exhaustion Confirmed — Avoid Chasing" if w5_exhaustion_triggered else None,
            items=w5_items,
        )

    # Part 2: 4-Category Pre-Buy Checklist
    pre_buy_checklist = [
        PreBuyCategory(
            category="Structure",
            items=[
                RuleCheck(
                    label="In Wave 2 or Wave 4? Pulled back in 3 waves?",
                    passed=wave_phase in ("wave_2", "wave_4") and is_three_wave_pullback,
                ),
                RuleCheck(
                    label="Respecting key Fib zone (0.618–0.786 W2; 0.382–0.50 W4)?",
                    passed=in_w2_sweet or (wave_phase == "wave_4" and w4_rule_ok),
                ),
                RuleCheck(
                    label="Retracement meeting an extension (Fib + Fib confluence)?",
                    passed=fib_stacking,
                ),
            ],
        ),
        PreBuyCategory(
            category="Momentum",
            items=[
                RuleCheck(
                    label="RSI oversold (<=30/35) AND showing bullish divergence?",
                    passed=rsi_oversold and rsi_bull_div,
                ),
                RuleCheck(
                    label="Divergence confirmed on multiple timeframes (Daily + Weekly)?",
                    passed=rsi_bull_div and mtf_bullish_div,
                ),
                RuleCheck(
                    label="MACD bullish cross at the level?",
                    passed=macd_bullish_cross,
                ),
            ],
        ),
        PreBuyCategory(
            category="Levels",
            items=[
                RuleCheck(
                    label="At a major MA (50/200 Daily, Weekly, or Monthly — longer = stronger)?",
                    passed=len(near_mas) > 0,
                ),
                RuleCheck(
                    label="At prior structural support (more prior touches = stronger)?",
                    passed=touch_count >= 2,
                ),
            ],
        ),
        PreBuyCategory(
            category="Volume & Discipline",
            items=[
                RuleCheck(
                    label="Capitulation spike OR volume dry-up into support + returning volume?",
                    passed=vol_sig,
                ),
                RuleCheck(
                    label="Starter, Add level, and Close-Based Invalidation Stop defined?",
                    passed=levels.invalidation is not None and levels.support is not None,
                ),
            ],
        ),
    ]

    # Predetermined Rule Checks summary list
    rules = [
        RuleCheck(label="Hard Rule 1: Wave 2 never closes below Wave 1 start", passed=w2_rule_ok, detail=w2_rule_detail),
        RuleCheck(label="Hard Rule 2: Wave 3 never shortest among W1, W3, W5", passed=w3_rule_ok, detail=w3_rule_detail),
        RuleCheck(
            label="Hard Rule 3: Wave 4 no overlap with W1 high" + (" (Diagonal Allowed)" if allow_diagonal_overlap else ""),
            passed=w4_rule_ok,
            detail=w4_rule_detail,
        ),
        RuleCheck(
            label="High-Probability Confluence (>= 2 independent reasons stacked)",
            passed=high_prob_confluence,
            detail=", ".join(confluence_reasons) if confluence_reasons else "Single factor only",
        ),
        RuleCheck(
            label="Close-based structure holding above invalidation & major MAs",
            passed=(levels.invalidation is None or close >= levels.invalidation) and not ma_failed,
            detail=f"Close ${close:.2f} vs Invalidation ${levels.invalidation:.2f}" if levels.invalidation else "No invalidation breach",
        ),
    ]

    # Status, Badge, Title, Summary
    status: StatusType = "neutral"
    if len(df) < 15 or len(pivots) < 2:
        status = "neutral"
        badge = "Insufficient Data"
        title = "Insufficient History for Wave Structure"
        summary = (
            f"Only {len(df)} {timeframe} bars available; at least 15 bars and 2 confirmed swings "
            "are needed for reliable Elliott Wave structure."
        )
    elif a_plus_setup:
        status = "bullish"
        badge = "A+ Setup"
        title = "A+ High-Conviction Wave 2 Confluence Setup"
        summary = (
            f"All 4 Echo Analysis A+ criteria aligned: contracting Wave 2 pullback into the 0.618–0.786 {scale_mode} Fib zone "
            f"with stacked confluence, volume confirmation ({entry_score}/5 Entry Reaction signs), and primary trend & momentum reclaim."
        )
    elif wave_phase == "wave_5" and w5_exhaustion_triggered:
        status = "bearish"
        badge = "W5 Exhaustion"
        title = "Wave 5 Exhaustion — Avoid Chasing"
        summary = (
            f"{w5_scorecard.score}/5 exhaustion signals firing in late-stage Wave 5. "
            "Tighten stops or scale out into the Fib target zone; once Wave 5 completes, the entire 1–5 impulse corrects."
        )
    elif wave_phase == "wave_5":
        status = "neutral"
        badge = "Wave 5 Late"
        title = "Late-Stage Wave 5 Approaching Target Zone"
        summary = (
            "Price is advancing in Wave 5 toward the dual-method Fib target zone. "
            "Monitor RSI/volume divergence and avoid chasing extended breakouts."
        )
    elif wave_phase == "wave_b":
        wave_a_depth = 0.0
        if len(labeled_pivots) >= 2 and labeled_pivots[0][0].price > 0:
            wave_a_depth = (labeled_pivots[0][0].price - labeled_pivots[1][0].price) / labeled_pivots[0][0].price
        if (not below_primary_50) and (not below_primary_200) and wave_a_depth < 0.20:
            status = "neutral"
            badge = "W-B Caution"
            title = "Pullback Bounce Inside Uptrend — Monitor Resistance"
            summary = (
                f"Price bounced after a {wave_a_depth * 100:.0f}% pullback while holding above its 50 & 200 SMA. "
                "Watch whether it clears the prior high or rejects into Wave C."
            )
        elif not _wave_b_confirmed(close, last_ema21, eff_spy):
            status = "neutral"
            badge = "W-B Caution"
            title = "Wave B Bounce — Await Confirmation"
            summary = "Watch for a close below EMA21 or SPY below its 200 DMA."
        else:
            status = "bearish"
            badge = "Wave B Trap"
            title = "Counter-Trend Wave B Bounce — Caution"
            summary = (
                f"Bounce following a {wave_a_depth * 100:.0f}% Wave A decline into the 0.50–0.786 retracement zone. "
                "Wave B frequently mimics a new uptrend before Wave C resumes lower."
            )
    elif wave_phase == "complex_wxy":
        status = "bearish"
        badge = "W–X–Y Alert"
        title = "Possible W–X–Y Complex Correction"
        summary = (
            "Price rolled over to new lows after an initial A–B–C bounce. "
            "Avoid forcing a new Wave 1 count until major structural resistance is reclaimed."
        )
    elif wave_phase == "wave_2":
        if deep_w2_warning or not w2_rule_ok or ma_failed:
            status = "neutral" if w2_rule_ok else "bearish"
            badge = "W2 Deep (0.886)" if w2_rule_ok else "W2 Invalidated"
            title = "Deep Wave 2 Pullback — Low Conviction" if w2_rule_ok else "Wave 2 Structure Invalidated"
            summary = w2_rule_detail
        elif w2_trend_blocked:
            status = "neutral"
            badge = "W2 Counter-Trend"
            ma_label_pair = "50 WMA & 200 WMA" if timeframe == "weekly" else "50 SMA & 200 SMA"
            reclaim_lbl = "50 WMA" if timeframe == "weekly" else "50 SMA"
            title = f"Wave 2 Bounce Below {ma_label_pair} — Wait for Reclaim"
            summary = (
                f"Price is in a confirmed downtrend below both its {reclaim_lbl} (${primary_50 or 0:.2f}) and "
                f"200 {'WMA' if timeframe == 'weekly' else 'SMA'} (${primary_200 or 0:.2f}). "
                f"Avoid catching falling knives until price reclaims the {reclaim_lbl}."
            )
        elif entry_score >= 2:
            status = "bullish"
            badge = "W2 Sweet Spot" if in_w2_sweet else "W2 Reversing"
            title = f"Wave 2 Pullback Turning Up ({entry_score}/5 Reaction Signs)"
            summary = (
                f"Price respected the {scale_mode}-scale Wave 2 zone with {entry_score}/5 Entry Reaction triggers "
                f"and {len(confluence_reasons)} stacked confluence reasons."
            )
        else:
            status = "neutral"
            badge = "W2 Coiling"
            title = "Wave 2 Pullback — Waiting for Reaction"
            summary = "Price is testing the Wave 2 Fib zone, but fewer than 2 Entry Reaction signs have triggered yet."
    elif wave_phase == "wave_4":
        if not w4_rule_ok:
            status = "bearish"
            badge = "W4 Overlap"
            title = "Wave 4 Overlapped Wave 1 High"
            summary = w4_rule_detail
        elif w4_trend_blocked:
            status = "neutral"
            if timeframe == "weekly":
                badge = "W4 Counter-Trend"
                title = "Wave 4 Below 50 & 200 WMA — Unconfirmed"
                summary = (
                    f"Price is in a confirmed weekly downtrend below both its 50 WMA (${primary_50 or 0:.2f}) and "
                    f"200 WMA (${primary_200 or 0:.2f}); a healthy Wave 4 pullback should hold above weekly trend support."
                )
            else:
                badge = "W4 Below 200 MA"
                title = "Wave 4 Below 200 SMA — Unconfirmed"
                summary = (
                    f"Price is below its 200 SMA (${primary_200 or 0:.2f}); a healthy Wave 4 pullback should hold above primary trend support."
                )
        elif entry_score >= 2:
            if timeframe == "weekly" and not (ewo_w3_peak_ok and ewo_w4_reset_ok):
                status = "neutral"
                badge = "W4 Weak EWO"
                title = "Wave 4 Lacks EWO Peak / Reset Structure"
                summary = "Weekly EWO (5–35) failed to make a higher peak on W3 or reset cleanly in W4."
            else:
                status = "bullish"
                badge = "W4 Support Hold"
                title = f"Wave 4 Pullback Holding ({entry_score}/5 Reaction Signs)"
                summary = (
                    f"Wave 4 held cleanly above Wave 1 High with {entry_score}/5 reaction checks. "
                    "Targeting Wave 5 extension zone."
                )
        else:
            status = "neutral"
            badge = "Wave 4 Flag"
            title = "Wave 4 Consolidation — Watching Support"
            summary = "Shallow pullback above Wave 1 High; monitor for bounce confirmation before Wave 5."
    elif wave_phase == "wave_3":
        if w2_rule_ok and w3_rule_ok and close >= last_ema21:
            status = "bullish"
            badge = "W3 Impulse" + (" (Ext)" if extended_w3_note else "")
            title = "Active Wave 3 Impulse Expansion"
            summary = (
                f"Clean impulse trend above 21 EMA ({scale_mode} scale). "
                + ("Extended >2.0x — verify wave degree. " if extended_w3_note else "Targeting 1.618 3-point extension. ")
                + (alternation_note or "")
            )
        else:
            status = "neutral"
            badge = "Trend Digesting"
            title = "Impulse Trend Consolidating"
            summary = "Trend structure remains intact on close basis; monitoring 21 EMA / Wave 1 support."
    else:
        status = "bullish" if entry_score >= 3 else "neutral"
        badge = "Wave C Zone"
        title = f"Corrective Wave C ({correction_type or 'A-B-C'})"
        summary = f"Evaluating Wave C completion with {entry_score}/5 reaction signs."

    # Weekly Point-of-Recognition Wave 3 Breakout (POR) when pullback gate did not fire
    is_pullback_bull = status == "bullish" and badge in ("A+ Setup", "W2 Sweet Spot", "W2 Reversing", "W4 Support Hold")
    if (
        timeframe == "weekly"
        and w3_por
        and not confirmed_downtrend
        and not is_pullback_bull
        and por_inv is not None
        and por_tgt_1272 is not None
        and por_tgt_1618 is not None
    ):
        status = "bullish"
        badge = "W3 Breakout"
        title = "Wave 3 Point-of-Recognition Breakout"
        w1_hi_txt = f"${w1_top.price:.2f}" if w1_top else "Wave 1 High"
        summary = (
            f"Weekly breakout above {w1_hi_txt} on {max(vol_ratio, vol3_max_ratio):.2f}x volume "
            "after a valid higher-low Wave 2 hold."
        )
        levels = Levels(
            target=por_tgt_1618,
            target_zone=[por_tgt_1272, por_tgt_1618],
            support=por_inv,
            support_zone=levels.support_zone or [por_inv, round(w1_top.price, 2) if w1_top else por_inv],
            invalidation=por_inv,
            invalidation_basis="close",
        )

    is_long = status == "bullish" and badge in LONG_BADGES
    if timeframe == "weekly" and is_long and not eff_spy.get("sma50_gt_200d", True):
        status = "neutral"
        badge = "Regime Caution (SPY 50<=200)"
        title = "Weekly Long Suppressed — SPY 50 DMA at or Below 200 DMA"
        summary = "Wait for the SPY 50 DMA to rise above its 200 DMA."
    elif timeframe == "daily" and is_long and not eff_spy.get("above_200d", True):
        spy_c = eff_spy.get("spy_close")
        spy_200 = eff_spy.get("spy_sma200")
        spy_txt = (
            f"SPY (${spy_c:.2f}) is below its 200 DMA (${spy_200:.2f})"
            if (spy_c is not None and spy_200 is not None)
            else "SPY is below its 200 DMA"
        )
        status = "neutral"
        badge = "Regime Caution (SPY<200)"
        title = "Daily Pullback Suppressed — SPY Below 200 DMA"
        summary = f"{spy_txt}; Daily v1.1 stands aside until market regime reclaims the 200 DMA."

    # Fast path for inner walk-forward backtest checkpoints (skip heavy series/commentary serialization)
    if not include_history and not include_backtest:
        return {
            "status": status,
            "badge": badge,
            "a_plus_setup": a_plus_setup,
            "wave_phase": wave_phase,
            "levels": levels.model_dump(),
        }

    # Build Active vs Two-Degree Historical Wave Structure
    active_start_idx = labeled_pivots[0][0].idx if labeled_pivots else None
    active_start_date = labeled_pivots[0][0].date if labeled_pivots else None

    # Time-bound active Fib zones & close-based Invalidation line to the active structure's START (0)
    if active_start_date:
        for z in zones:
            z["start_time"] = active_start_date
        for pl in price_lines:
            pl["start_time"] = active_start_date

    active_zigzag_pivots = (
        [p for p in pivots if active_start_idx is None or p.idx >= active_start_idx]
        if pivots
        else []
    )
    active_zigzag = [{"time": p.date, "value": round(p.price, 4)} for p in active_zigzag_pivots]
    zigzag_points = [{"time": p.date, "value": round(p.price, 4)} for p in pivots]

    markers = []
    for piv, lbl in labeled_pivots:
        is_high = piv.kind == "high"
        markers.append({
            "time": piv.date,
            "position": "aboveBar" if is_high else "belowBar",
            "color": "#f59e0b" if lbl in ("A", "B", "C", "X", "Y", "W (C)") else ("#10b981" if not is_high else "#38bdf8"),
            "shape": "arrowDown" if is_high else "arrowUp",
            "text": lbl,
        })

    # Two-degree Macro + Nested Subwaves across the visible chart window
    vis_bars = 260 if timeframe == "weekly" else 520
    min_vis_date = df.index[max(0, len(df) - vis_bars)].strftime("%Y-%m-%d")

    if include_history:
        macro_pivs = detect_zigzag_pivots(df, sensitivity="macro", timeframe=timeframe)
        sub_sens = "tight" if sensitivity in ("tight", "medium") else "medium"
        sub_pivs = detect_zigzag_pivots(df, sensitivity=sub_sens, timeframe=timeframe)
        two_deg = build_two_degree_wave_structure(
            macro_pivots=macro_pivs,
            sub_pivots=sub_pivs,
            active_labeled_pivots=labeled_pivots,
            active_meta={
                "badge": badge,
                "wave_phase": wave_phase,
                "rules_passed": sum(1 for r in rules[:3] if r.passed),
                "rules_total": 3,
                "fib_summary": correction_type or title,
                "zones": zones,
            },
            df=df,
            use_log=use_log,
            allow_diagonal_overlap=allow_diagonal_overlap,
            min_visible_date=min_vis_date,
        )
        wave_cycles = two_deg["cycles"]
        wave_history_recent_first = two_deg["cycles_recent_first"]
        past_zigzag = [
            {"time": pt["time"], "value": pt["price"]}
            for cyc in wave_cycles
            if cyc["status"] != "active"
            for pt in cyc["macro_points"]
        ]
        past_markers = [
            {
                "time": pt["time"],
                "position": "aboveBar" if pt["kind"] == "high" else "belowBar",
                "color": "#64748b",
                "shape": "circle",
                "text": pt["label"],
            }
            for cyc in wave_cycles
            if cyc["status"] != "active"
            for pt in cyc["macro_points"]
        ]
    else:
        wave_cycles = []
        wave_history_recent_first = []
        past_zigzag = []
        past_markers = []

    # Zero-lookahead walk-forward backtest using this exact engine
    backtest_payload = (
        run_walk_forward_backtest(
            df=df,
            timeframe=timeframe,
            sensitivity=sensitivity,
            allow_diagonal_overlap=allow_diagonal_overlap,
            evaluate_fn=_evaluate_variant,
            htf_timeline=None,
            spy_timeline=spy_timeline,
        )
        if include_backtest
        else None
    )

    # Include 50 and 200 EMA series (trimmed to chart display window in pipeline)
    def _series_points(s: pd.Series) -> list[dict[str, Any]]:
        pts = []
        for idx, val in s.dropna().items():
            pts.append({"time": idx.strftime("%Y-%m-%d"), "value": round(float(val), 4)})
        return pts

    scorecards: dict[str, Scorecard] = {
        "entry_reaction": entry_scorecard,
        "a_plus": Scorecard(
            title="A+ High-Conviction Detector",
            score=a_plus_score,
            total=len(aplus_items),
            threshold_alert="A+ High-Conviction Setup Active!" if a_plus_setup else None,
            items=aplus_items,
        ),
    }
    if w5_scorecard is not None:
        scorecards["wave5_exhaustion"] = w5_scorecard

    commentary = _build_commentary(
        wave_phase=wave_phase,
        levels=levels,
        w5_exhaustion_triggered=w5_exhaustion_triggered,
        wxy_alert=wxy_alert,
    )
    latest_atr14 = (
        round(float(atr_series.iloc[-1]), 2)
        if (atr_series is not None and len(atr_series) > 0 and not np.isnan(atr_series.iloc[-1]))
        else None
    )
    trade_plan = _build_trade_plan(
        timeframe=timeframe,
        status=status,
        badge=badge,
        wave_phase=wave_phase,
        close=close,
        last_bar_high=float(highs_arr[-1]) if len(highs_arr) > 0 else close,
        levels=levels,
        w1_top=w1_top,
        corr_tl_price=corr_tl_price,
        corr_tl_break=corr_tl_break,
        w2_time_ratio=w2_time_ratio,
        alt_violation=alt_violation,
        ewo_w3_peak_ok=ewo_w3_peak_ok,
        ewo_w4_reset_ok=ewo_w4_reset_ok,
        w3_por=w3_por and (not confirmed_downtrend),
        eff_htf=eff_htf,
        w5_score=w5_score_val,
        w5_confirm_ok=w5_confirm_ok,
        vol_ratio=vol_ratio,
        vol3_max_ratio=vol3_max_ratio,
        eff_spy=eff_spy,
        atr_14=latest_atr14,
    )
    latest_ewo = round(float(ewo_arr[-1]), 2) if (len(ewo_arr) > 0 and not np.isnan(ewo_arr[-1])) else None

    return {
        "status": status,
        "badge": badge,
        "a_plus_setup": a_plus_setup,
        "wave_phase": wave_phase,
        "correction_type": correction_type,
        "alternation_note": alternation_note,
        "scale_mode": scale_mode,
        "title": title,
        "summary": summary,
        "levels": levels.model_dump(),
        "rules": [r.model_dump() for r in rules],
        "metrics": {
            "rsi_14": round(float(rsi.iloc[-1]), 1),
            "ewo_5_35": latest_ewo,
            "atr_14": latest_atr14,
            "chandelier_trail_mult": 3.0 if timeframe == "weekly" else 2.5,
            "spy_above_200d": bool(eff_spy.get("above_200d", True)),
            "spy_50_gt_200d": bool(eff_spy.get("sma50_gt_200d", True)),
            "ema_9": round(last_ema9, 2),
            "ema_21": round(last_ema21, 2),
            "ma_50_d": ma_hierarchy.get("sma_50_d"),
            "ma_200_d": ma_hierarchy.get("sma_200_d"),
            "ma_50_w": ma_hierarchy.get("sma_50_w"),
            "ma_200_w": ma_hierarchy.get("sma_200_w"),
            "confluence_count": len(set(confluence_reasons)),
            "confluence_reasons": confluence_reasons,
            "touch_count": touch_count,
            "entry_reaction_score": f"{entry_score}/{len(entry_items)}",
            "w5_exhaustion_score": f"{w5_scorecard.score}/{w5_scorecard.total}" if w5_scorecard else None,
            "pivot_count": len(pivots),
            "past_cycles_count": max(0, len(wave_cycles) - 1),
        },
        "scorecards": {k: v.model_dump() for k, v in scorecards.items()},
        "pre_buy_checklist": [c.model_dump() for c in pre_buy_checklist],
        "commentary": commentary.model_dump(),
        "wave_history": wave_history_recent_first,
        "backtest": backtest_payload,
        "trade_plan": trade_plan,
        "overlays": {
            "zigzag": zigzag_points,
            "past_zigzag": past_zigzag,
            "active_zigzag": active_zigzag,
            "wave_cycles": wave_cycles,
            "active_start_date": active_start_date,
            "markers": markers,
            "past_markers": past_markers,
            "backtest_markers": backtest_payload["markers"] if backtest_payload else [],
            "zones": zones,
            "price_lines": price_lines,
            "ema_50": _series_points(ema50),
            "ema_200": _series_points(ema200),
            "ema_9": _series_points(ema9),
            "ema_21": _series_points(ema21),
        },
    }


def analyze_elliott_wave(
    df: pd.DataFrame,
    timeframe: str,
    ma_hierarchy: dict[str, float | None],
    weekly_df: pd.DataFrame | None = None,
    include_backtest: bool = True,
    spy_df: pd.DataFrame | None = None,
) -> PackageResult:
    """Run Package 1 across all 6 UI variants (Tight/Medium/Wide x Diagonal Overlap Off/On)."""
    mtf_bullish_div = False
    live_htf: dict[str, bool] | None = None
    spy_timeline = _build_spy_regime_timeline(spy_df)

    if timeframe == "daily":
        from backend.resample import resample_ohlcv

        eff_weekly_df = (
            weekly_df
            if weekly_df is not None
            else (resample_ohlcv(df, "weekly") if len(df) >= 25 else None)
        )
        live_htf = _compute_live_htf_state(eff_weekly_df)
    else:
        eff_weekly_df = weekly_df

    if eff_weekly_df is not None and len(eff_weekly_df) >= 25:
        w_rsi = compute_rsi(eff_weekly_df["close"], 14)
        mtf_bullish_div, _, _ = _detect_rsi_bullish_divergence(eff_weekly_df, w_rsi, lookback=35)

    variants: dict[str, dict[str, Any]] = {}
    for sens in ("tight", "medium", "wide"):
        for diag in (False, True):
            key = f"{sens}_{'diag' if diag else 'strict'}"
            variants[key] = _evaluate_variant(
                df=df,
                timeframe=timeframe,
                sensitivity=sens,
                allow_diagonal_overlap=diag,
                ma_hierarchy=ma_hierarchy,
                mtf_bullish_div=mtf_bullish_div,
                include_history=True,
                include_backtest=include_backtest,
                htf_state=live_htf,
                htf_timeline=None,
                spy_timeline=spy_timeline,
            )

    default_v = variants["medium_strict"]
    return PackageResult(
        package_id="pkg1_elliott_wave",
        package_num=1,
        name="Elliott Wave & Trend Structure",
        status=default_v["status"],
        badge=default_v["badge"],
        a_plus_setup=default_v["a_plus_setup"],
        wave_phase=default_v["wave_phase"],
        correction_type=default_v["correction_type"],
        alternation_note=default_v["alternation_note"],
        scale_mode=default_v["scale_mode"],
        title=default_v["title"],
        summary=default_v["summary"],
        levels=Levels(**default_v["levels"]),
        rules=[RuleCheck(**r) for r in default_v["rules"]],
        metrics=default_v["metrics"],
        scorecards={k: Scorecard(**v) for k, v in default_v["scorecards"].items()},
        pre_buy_checklist=[PreBuyCategory(**c) for c in default_v["pre_buy_checklist"]],
        commentary=CommentaryBlock(**default_v["commentary"]),
        wave_history=default_v["wave_history"],
        backtest=default_v["backtest"],
        trade_plan=default_v["trade_plan"],
        overlays=default_v["overlays"],
        variants=variants,
    )
