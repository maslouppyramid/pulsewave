"""Shared Long-Term Macro Geometry Engine (Macro Log-Fibs, Fib Speed Fans, Gann Fans, Log Channels).

Computes non-repainting, zoom-invariant macro geometry anchored to confirmed 6-year cycle swings
in normalized bar-index x log-price space:
    P_k(i) = P_0 * exp(k * m_log * (i - i_0))

Designed as a timeframe-level shared overlay (`shared_overlays.macro_geometry`) so it can be toggled
On/Off independently across Package 1 (Elliott Wave), Package 6 (Relative Strength), and all future
packages without duplicating payload data across Package 1 variants.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from backend.packages.pkg1_elliott_wave import Pivot, detect_zigzag_pivots

FIB_RETRACE_RATIOS: tuple[tuple[float, str], ...] = (
    (0.236, "0.236"),
    (0.382, "0.382"),
    (0.500, "0.50"),
    (0.618, "0.618"),
    (0.786, "0.786"),
)
FIB_EXT_RATIOS: tuple[tuple[float, str], ...] = (
    (1.272, "1.272"),
    (1.618, "1.618"),
)

# Fib Speed Resistance Fan pace multipliers (price-side fractions of primary log velocity)
FIB_FAN_RAYS: tuple[tuple[float, str, bool], ...] = (
    (0.236, "F 0.236", False),
    (0.382, "F 0.382", False),
    (0.500, "F 0.50", True),
    (0.618, "F 0.618", True),
    (0.786, "F 0.786", False),
    (1.000, "F 1.0", True),
)

# Self-calibrated symmetrical Gann angles relative to the stock's macro 1x1 log velocity
GANN_PRIMARY_RAYS: tuple[tuple[float, str, bool], ...] = (
    (0.125, "1×8", False),
    (0.250, "1×4", False),
    (0.333, "1×3", False),
    (0.500, "1×2", False),
    (1.000, "1×1", True),
    (2.000, "2×1", False),
    (4.000, "4×1", False),
)

GANN_SECONDARY_RAYS: tuple[tuple[float, str, bool], ...] = (
    (0.250, "1×4", False),
    (0.500, "1×2", False),
    (1.000, "1×1", True),
    (2.000, "2×1", False),
)


def _log_fib_retrace(p_start: float, p_end: float, ratio: float) -> float:
    ls = math.log(max(p_start, 1e-9))
    le = math.log(max(p_end, 1e-9))
    return float(math.exp(le - ratio * (le - ls)))


def _log_fib_ext(p_low: float, p_high: float, ratio: float) -> float:
    lo = math.log(max(p_low, 1e-9))
    hi = math.log(max(p_high, 1e-9))
    return float(math.exp(lo + ratio * (hi - lo)))


def _date_to_pos(dates: list[str], target_date: str) -> int:
    """Return index of first date >= target_date, clamped to [0, len(dates)-1]."""
    if not dates:
        return 0
    lo, hi = 0, len(dates) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if dates[mid] < target_date:
            lo = mid + 1
        else:
            hi = mid
    return lo


def _sample_log_ray(
    all_dates: list[str],
    visible_dates: list[str],
    anchor_idx: int,
    anchor_price: float,
    slope_log_per_bar: float,
    vis_low: float,
    vis_high: float,
    max_samples: int = 14,
) -> tuple[list[dict[str, Any]], float, float] | None:
    """Sample a log-space ray onto visible chart dates with exact prices and right-edge projection.

    Returns (points, active_price_now, projected_price_plus_8) or None if ray stays completely
    far outside the visible chart price range.
    """
    if not visible_dates or anchor_price <= 0:
        return None

    vis_start_date = visible_dates[0]
    vis_start_global = _date_to_pos(all_dates, vis_start_date)
    end_global = len(all_dates) - 1
    ray_start_global = max(anchor_idx, vis_start_global)
    if ray_start_global > end_global:
        return None

    # Build evenly spaced global indices across [ray_start_global, end_global]
    span = end_global - ray_start_global
    if span <= 0:
        sample_globals = [ray_start_global]
    elif span <= max_samples:
        sample_globals = list(range(ray_start_global, end_global + 1))
    else:
        sample_globals = sorted(
            {round(float(v)) for v in np.linspace(ray_start_global, end_global, max_samples)}
        )

    log_p0 = math.log(anchor_price)
    lower_clip = max(1e-6, vis_low * 0.20)
    upper_clip = vis_high * 5.0

    points: list[dict[str, Any]] = []
    any_in_band = False
    band_lo = vis_low * 0.55
    band_hi = vis_high * 1.85

    for g_idx in sample_globals:
        dt = all_dates[g_idx]
        if dt < vis_start_date:
            continue
        delta = g_idx - anchor_idx
        exp_arg = log_p0 + slope_log_per_bar * delta
        # Prevent floating overflow on steep 4x1 rays over long spans
        if exp_arg > 18.0 or exp_arg < -14.0:
            continue
        price = math.exp(exp_arg)
        if lower_clip <= price <= upper_clip:
            points.append({"time": dt, "price": round(price, 4)})
            if band_lo <= price <= band_hi:
                any_in_band = True

    if len(points) < 2 or not any_in_band:
        return None

    # Exact current-bar and +8-bar projected price for subtle right-margin ray extension
    now_arg = log_p0 + slope_log_per_bar * (end_global - anchor_idx)
    proj_arg = log_p0 + slope_log_per_bar * (end_global + 8 - anchor_idx)
    active_now = round(math.exp(max(-14.0, min(18.0, now_arg))), 4)
    proj_8 = round(math.exp(max(-14.0, min(18.0, proj_arg))), 4)
    return points, active_now, proj_8


def _sample_log_segment(
    all_dates: list[str],
    visible_dates: list[str],
    idx_start: int,
    p_start: float,
    idx_end: int,
    p_end: float,
    vis_low: float,
    vis_high: float,
    max_samples: int = 14,
) -> tuple[list[dict[str, Any]], float | None] | None:
    """Sample a finite log-space segment between two bar indices, clamped onto visible dates."""
    if not visible_dates or idx_end <= idx_start or p_start <= 0 or p_end <= 0:
        return None

    vis_start_date = visible_dates[0]
    vis_start_global = _date_to_pos(all_dates, vis_start_date)
    end_global = len(all_dates) - 1
    seg_start = max(idx_start, vis_start_global)
    seg_end = min(idx_end, end_global)
    if seg_end <= seg_start:
        return None

    span = seg_end - seg_start
    if span <= max_samples:
        sample_globals = list(range(seg_start, seg_end + 1))
    else:
        sample_globals = sorted(
            {round(float(v)) for v in np.linspace(seg_start, seg_end, max_samples)}
        )

    log_p0 = math.log(p_start)
    m_log = (math.log(p_end) - log_p0) / float(idx_end - idx_start)
    lower_clip = max(1e-6, vis_low * 0.20)
    upper_clip = vis_high * 5.0
    band_lo = vis_low * 0.45
    band_hi = vis_high * 2.25

    points: list[dict[str, Any]] = []
    any_in_band = False
    for g_idx in sample_globals:
        dt = all_dates[g_idx]
        if dt < vis_start_date:
            continue
        exp_arg = log_p0 + m_log * (g_idx - idx_start)
        if exp_arg > 18.0 or exp_arg < -14.0:
            continue
        price = math.exp(exp_arg)
        if lower_clip <= price <= upper_clip:
            points.append({"time": dt, "price": round(price, 4)})
            if band_lo <= price <= band_hi:
                any_in_band = True

    if len(points) < 2 or not any_in_band:
        return None

    projected_price: float | None = None
    if idx_end > end_global:
        proj_target_idx = min(idx_end, end_global + 6)
        proj_arg = log_p0 + m_log * (proj_target_idx - idx_start)
        projected_price = round(math.exp(max(-14.0, min(18.0, proj_arg))), 4)
    return points, projected_price


def _extract_macro_anchors(base_df: pd.DataFrame, base_tf: str) -> dict[str, Any] | None:
    """Identify dominant 6Y macro cycle anchors (primary leg, optional counter leg, and 3-pivot channel)."""
    n = len(base_df)
    if n < 15:
        return None

    highs = base_df["high"].to_numpy(dtype=float)
    lows = base_df["low"].to_numpy(dtype=float)
    dates = [idx.strftime("%Y-%m-%d") for idx in base_df.index]

    pivots = detect_zigzag_pivots(base_df, sensitivity="macro", timeframe=base_tf, dates=dates)
    if len(pivots) < 2:
        pivots = detect_zigzag_pivots(base_df, sensitivity="wide", timeframe=base_tf, dates=dates)
    if len(pivots) < 2:
        pivots = detect_zigzag_pivots(base_df, sensitivity="medium", timeframe=base_tf, dates=dates)

    # Absolute 6Y macro cycle extremes
    idx_lo = int(np.argmin(lows))
    idx_hi = int(np.argmax(highs))
    p_lo = float(lows[idx_lo])
    p_hi = float(highs[idx_hi])
    if p_lo <= 0 or p_hi <= p_lo * 1.05:
        return None

    min_leg_bars = 4 if base_tf == "weekly" else 12
    primary_fan: dict[str, Any] | None = None
    secondary_fan: dict[str, Any] | None = None

    if idx_lo < idx_hi and (idx_hi - idx_lo) >= min_leg_bars:
        # Secular / macro rising leg: Low -> High
        primary_fan = {
            "id": "macro-up",
            "direction": "up",
            "anchor_a": {"time": dates[idx_lo], "price": round(p_lo, 4)},
            "anchor_b": {"time": dates[idx_hi], "price": round(p_hi, 4)},
            "label": f"Macro Low ({dates[idx_lo][:7]}) → High ({dates[idx_hi][:7]})",
        }
        # Optional counter-trend descending fan from macro high if meaningful pullback developed after peak
        if (n - 1 - idx_hi) >= min_leg_bars:
            post_lows = lows[idx_hi + 1 :]
            rel_trough = int(np.argmin(post_lows))
            trough_idx = idx_hi + 1 + rel_trough
            trough_p = float(lows[trough_idx])
            drawdown = (p_hi - trough_p) / max(p_hi, 1e-9)
            if drawdown >= 0.16 and (trough_idx - idx_hi) >= 2:
                secondary_fan = {
                    "id": "macro-down-counter",
                    "direction": "down",
                    "anchor_a": {"time": dates[idx_hi], "price": round(p_hi, 4)},
                    "anchor_b": {"time": dates[trough_idx], "price": round(trough_p, 4)},
                    "label": f"Macro High ({dates[idx_hi][:7]}) → Low ({dates[trough_idx][:7]})",
                }
    elif idx_hi < idx_lo and (idx_lo - idx_hi) >= min_leg_bars:
        # Macro bear cycle leg: High -> Low
        primary_fan = {
            "id": "macro-down",
            "direction": "down",
            "anchor_a": {"time": dates[idx_hi], "price": round(p_hi, 4)},
            "anchor_b": {"time": dates[idx_lo], "price": round(p_lo, 4)},
            "label": f"Macro High ({dates[idx_hi][:7]}) → Low ({dates[idx_lo][:7]})",
        }
        # Optional ascending recovery fan off the macro bottom
        if (n - 1 - idx_lo) >= min_leg_bars:
            post_highs = highs[idx_lo + 1 :]
            rel_peak = int(np.argmax(post_highs))
            peak_idx = idx_lo + 1 + rel_peak
            peak_p = float(highs[peak_idx])
            rebound = (peak_p / max(p_lo, 1e-9)) - 1.0
            if rebound >= 0.20 and (peak_idx - idx_lo) >= 2:
                secondary_fan = {
                    "id": "macro-up-recovery",
                    "direction": "up",
                    "anchor_a": {"time": dates[idx_lo], "price": round(p_lo, 4)},
                    "anchor_b": {"time": dates[peak_idx], "price": round(peak_p, 4)},
                    "label": f"Macro Bottom ({dates[idx_lo][:7]}) → Recovery ({dates[peak_idx][:7]})",
                }
    elif len(pivots) >= 2:
        # Fallback to the widest macro ZigZag leg if global min/max were too close in time
        best_leg: tuple[float, Pivot, Pivot] | None = None
        for k in range(len(pivots) - 1):
            a, b = pivots[k], pivots[k + 1]
            if b.idx - a.idx >= 3 and a.price > 0 and b.price > 0:
                mag = abs(math.log(b.price) - math.log(a.price))
                if best_leg is None or mag > best_leg[0]:
                    best_leg = (mag, a, b)
        if best_leg is not None:
            _, a, b = best_leg
            direction = "up" if b.price > a.price else "down"
            primary_fan = {
                "id": f"macro-{direction}",
                "direction": direction,
                "anchor_a": {"time": a.date, "price": round(a.price, 4)},
                "anchor_b": {"time": b.date, "price": round(b.price, 4)},
                "label": f"Macro Swing ({a.date[:7]} → {b.date[:7]})",
            }

    # 3-Pivot Symmetrical Log Channel from the last 3 confirmed macro pivots
    channel_anchors: dict[str, Any] | None = None
    if len(pivots) >= 3:
        pA, pB, pC = pivots[-3], pivots[-2], pivots[-1]
        if (
            pA.kind == pC.kind
            and pA.kind != pB.kind
            and (pC.idx - pA.idx) >= (4 if base_tf == "weekly" else 14)
            and pA.price > 0
            and pB.price > 0
            and pC.price > 0
        ):
            ch_dir = "up" if pC.price >= pA.price else "down"
            channel_anchors = {
                "direction": ch_dir,
                "base_kind": pA.kind,
                "pA": {"time": pA.date, "price": round(pA.price, 4)},
                "pB": {"time": pB.date, "price": round(pB.price, 4)},
                "pC": {"time": pC.date, "price": round(pC.price, 4)},
            }

    return {
        "cycle_low": {"time": dates[idx_lo], "price": round(p_lo, 4)},
        "cycle_high": {"time": dates[idx_hi], "price": round(p_hi, 4)},
        "primary_direction": primary_fan["direction"] if primary_fan else ("up" if idx_lo < idx_hi else "down"),
        "primary_fan": primary_fan,
        "secondary_fan": secondary_fan,
        "channel_anchors": channel_anchors,
    }


def _project_geometry_to_timeframe(
    tf_df: pd.DataFrame,
    visible_dates: list[str],
    anchors: dict[str, Any],
) -> dict[str, Any]:
    """Project macro cycle anchors onto a target timeframe's bar grid (Daily or Weekly)."""
    if tf_df.empty or not visible_dates:
        return {"available": False}

    all_dates = [idx.strftime("%Y-%m-%d") for idx in tf_df.index]
    vis_start_idx = _date_to_pos(all_dates, visible_dates[0])
    vis_slice = tf_df.iloc[vis_start_idx:]
    if vis_slice.empty:
        return {"available": False}

    vis_low = float(vis_slice["low"].min())
    vis_high = float(vis_slice["high"].max())
    vis_start_date = visible_dates[0]

    p_lo = float(anchors["cycle_low"]["price"])
    p_hi = float(anchors["cycle_high"]["price"])
    t_lo = str(anchors["cycle_low"]["time"])
    t_hi = str(anchors["cycle_high"]["time"])
    is_up_cycle = anchors["primary_direction"] == "up"

    # 1. Long-Term Horizontal Macro Log-Fib Levels
    horizontal_levels: list[dict[str, Any]] = []
    # Clamp level start date to visible window so line always renders cleanly from left edge if anchor is older
    anchor_start = min(t_lo, t_hi)
    level_start_time = max(anchor_start, vis_start_date)

    # Retracement levels (from High down toward Low in an up-cycle, or from Low up toward High in a down-cycle)
    ret_from, ret_to = (p_lo, p_hi) if is_up_cycle else (p_hi, p_lo)
    for ratio, lbl in FIB_RETRACE_RATIOS:
        lvl_price = _log_fib_retrace(ret_from, ret_to, ratio)
        if vis_low * 0.48 <= lvl_price <= vis_high * 2.15:
            horizontal_levels.append(
                {
                    "ratio": ratio,
                    "label": f"M-Fib {lbl}",
                    "price": round(lvl_price, 2),
                    "kind": "retrace",
                    "emphasis": ratio in (0.5, 0.618),
                    "start_time": level_start_time,
                }
            )

    # Macro 0% & 100% cycle boundary anchors if near visible price
    for bound_p, bound_lbl in ((p_hi, "Macro High"), (p_lo, "Macro Low")):
        if vis_low * 0.50 <= bound_p <= vis_high * 2.10:
            horizontal_levels.append(
                {
                    "ratio": 1.0 if bound_lbl == "Macro High" else 0.0,
                    "label": bound_lbl,
                    "price": round(bound_p, 2),
                    "kind": "extreme",
                    "emphasis": False,
                    "start_time": level_start_time,
                }
            )

    # Macro upside log extensions when price is within 35% of the cycle high
    if is_up_cycle and vis_high >= p_hi * 0.65:
        for ratio, lbl in FIB_EXT_RATIOS:
            ext_p = _log_fib_ext(p_lo, p_hi, ratio)
            if vis_low * 0.50 <= ext_p <= vis_high * 2.35:
                horizontal_levels.append(
                    {
                        "ratio": ratio,
                        "label": f"M-Ext {lbl}",
                        "price": round(ext_p, 2),
                        "kind": "extension",
                        "emphasis": ratio == 1.618,
                        "start_time": level_start_time,
                    }
                )

    horizontal_levels.sort(key=lambda x: x["price"], reverse=True)

    # Helper to build either Fib Speed Fan or Gann Fan rays from an anchor pair
    def _build_fan(
        fan_spec: dict[str, Any] | None,
        kind: str,
        ray_defs: tuple[tuple[float, str, bool], ...],
        is_secondary: bool = False,
    ) -> dict[str, Any] | None:
        if not fan_spec:
            return None
        a_time = str(fan_spec["anchor_a"]["time"])
        b_time = str(fan_spec["anchor_b"]["time"])
        a_price = float(fan_spec["anchor_a"]["price"])
        b_price = float(fan_spec["anchor_b"]["price"])

        idx_a = _date_to_pos(all_dates, a_time)
        idx_b = _date_to_pos(all_dates, b_time)
        if idx_b <= idx_a or a_price <= 0 or b_price <= 0:
            return None

        m_log = (math.log(b_price) - math.log(a_price)) / float(idx_b - idx_a)
        rays: list[dict[str, Any]] = []
        for mult, r_lbl, emphasis in ray_defs:
            sampled = _sample_log_ray(
                all_dates=all_dates,
                visible_dates=visible_dates,
                anchor_idx=idx_a,
                anchor_price=a_price,
                slope_log_per_bar=m_log * mult,
                vis_low=vis_low,
                vis_high=vis_high,
            )
            if sampled is None:
                continue
            pts, active_now, proj_8 = sampled
            rays.append(
                {
                    "label": r_lbl,
                    "multiplier": mult,
                    "emphasis": emphasis and not is_secondary,
                    "active_price": active_now,
                    "projected_price": proj_8,
                    "points": pts,
                }
            )
        if not rays:
            return None
        return {
            "id": f"{kind}-{fan_spec['id']}",
            "kind": kind,
            "direction": fan_spec["direction"],
            "secondary": is_secondary,
            "label": fan_spec["label"],
            "anchor_a": fan_spec["anchor_a"],
            "anchor_b": fan_spec["anchor_b"],
            "rays": rays,
        }

    # 2. Fib Speed Resistance Fans (Primary + optional counter-trend secondary)
    fib_fans: list[dict[str, Any]] = []
    pf_fib = _build_fan(anchors.get("primary_fan"), "fib_fan", FIB_FAN_RAYS, is_secondary=False)
    if pf_fib:
        fib_fans.append(pf_fib)
    sf_fib = _build_fan(
        anchors.get("secondary_fan"),
        "fib_fan",
        ((0.382, "F 0.382", False), (0.500, "F 0.50", True), (0.618, "F 0.618", True), (1.000, "F 1.0", False)),
        is_secondary=True,
    )
    if sf_fib:
        fib_fans.append(sf_fib)

    # 3. 3-Pivot Symmetrical Log Channel (part of Macro Fibs toggle)
    channel_obj: dict[str, Any] | None = None
    ch = anchors.get("channel_anchors")
    if ch:
        idx_a = _date_to_pos(all_dates, str(ch["pA"]["time"]))
        idx_b = _date_to_pos(all_dates, str(ch["pB"]["time"]))
        idx_c = _date_to_pos(all_dates, str(ch["pC"]["time"]))
        p_a = float(ch["pA"]["price"])
        p_b = float(ch["pB"]["price"])
        p_c = float(ch["pC"]["price"])
        if idx_c > idx_a and p_a > 0 and p_b > 0 and p_c > 0:
            slope_ch = (math.log(p_c) - math.log(p_a)) / float(idx_c - idx_a)
            # Parallel rail through B evaluated back at idx_a in log-space
            log_base_at_a = math.log(p_a)
            log_opp_at_a = math.log(p_b) - slope_ch * float(idx_b - idx_a)
            log_upper_a = max(log_base_at_a, log_opp_at_a)
            log_lower_a = min(log_base_at_a, log_opp_at_a)
            log_mid_a = 0.5 * (log_upper_a + log_lower_a)

            if -14.0 < log_lower_a < log_upper_a < 18.0:
                u_res = _sample_log_ray(all_dates, visible_dates, idx_a, math.exp(log_upper_a), slope_ch, vis_low, vis_high)
                m_res = _sample_log_ray(all_dates, visible_dates, idx_a, math.exp(log_mid_a), slope_ch, vis_low, vis_high)
                l_res = _sample_log_ray(all_dates, visible_dates, idx_a, math.exp(log_lower_a), slope_ch, vis_low, vis_high)
                if u_res and m_res and l_res:
                    channel_obj = {
                        "direction": ch["direction"],
                        "upper": {"label": "CH HI", "active_price": u_res[1], "projected_price": u_res[2], "points": u_res[0]},
                        "median": {"label": "CH MID", "active_price": m_res[1], "projected_price": m_res[2], "points": m_res[0]},
                        "lower": {"label": "CH LO", "active_price": l_res[1], "projected_price": l_res[2], "points": l_res[0]},
                    }

    # 4. Self-Calibrated Symmetrical Gann Fans (Primary + Counter-Trend for X-symmetry intersections)
    gann_fans: list[dict[str, Any]] = []
    pf_gann = _build_fan(anchors.get("primary_fan"), "gann_fan", GANN_PRIMARY_RAYS, is_secondary=False)
    if pf_gann:
        gann_fans.append(pf_gann)
    sf_gann = _build_fan(anchors.get("secondary_fan"), "gann_fan", GANN_SECONDARY_RAYS, is_secondary=True)
    if sf_gann:
        gann_fans.append(sf_gann)

    # 5. Gann Square (Price Eighths x Time Cycle Divisions + X / Diamond + Square 2 Mirror)
    gann_square: dict[str, Any] | None = None
    p_fan = anchors.get("primary_fan")
    if p_fan:
        idx_a = _date_to_pos(all_dates, str(p_fan["anchor_a"]["time"]))
        idx_b = _date_to_pos(all_dates, str(p_fan["anchor_b"]["time"]))
        a_price = float(p_fan["anchor_a"]["price"])
        b_price = float(p_fan["anchor_b"]["price"])
        end_global = len(all_dates) - 1
        span = idx_b - idx_a

        if span >= 4 and a_price > 0 and b_price > 0:
            sq_lo = min(a_price, b_price)
            sq_hi = max(a_price, b_price)
            log_lo = math.log(sq_lo)
            log_hi = math.log(sq_hi)
            sq_mid = math.exp(0.5 * (log_lo + log_hi))
            idx_mid = round(0.5 * (idx_a + idx_b))
            has_mirror = end_global > idx_b
            box_right_idx = idx_b if not has_mirror else min(idx_b + span, end_global)

            if box_right_idx > vis_start_idx:
                sq_start_time = max(all_dates[idx_a], vis_start_date)
                sq_ext_end_time = all_dates[min(box_right_idx, end_global)]

                sq_price_levels: list[dict[str, Any]] = []
                for r, lbl in (
                    (0.0, "0/8"),
                    (0.25, "2/8"),
                    (0.375, "3/8"),
                    (0.5, "4/8"),
                    (0.625, "5/8"),
                    (0.75, "6/8"),
                    (1.0, "8/8"),
                ):
                    lvl_p = math.exp(log_lo + r * (log_hi - log_lo))
                    if vis_low * 0.45 <= lvl_p <= vis_high * 2.25:
                        sq_price_levels.append(
                            {
                                "ratio": r,
                                "label": lbl,
                                "price": round(lvl_p, 2),
                                "emphasis": r in (0.0, 0.5, 1.0),
                                "start_time": sq_start_time,
                                "end_time": sq_ext_end_time,
                            }
                        )

                sq_time_lines: list[dict[str, Any]] = []
                next_turn: dict[str, Any] | None = None
                for r, lbl in (
                    (0.0, "T0"),
                    (0.25, "T 2/8"),
                    (0.5, "T 4/8"),
                    (0.75, "T 6/8"),
                    (1.0, "T 1.0"),
                    (1.25, "T 1.25"),
                    (1.5, "T 1.5"),
                    (1.618, "T 1.618"),
                    (2.0, "T 2.0"),
                ):
                    t_idx = round(idx_a + r * span)
                    if t_idx > end_global and next_turn is None:
                        next_turn = {"label": lbl, "bars_ahead": int(t_idx - end_global)}
                    if vis_start_idx <= t_idx <= end_global:
                        sq_time_lines.append(
                            {
                                "ratio": r,
                                "label": lbl,
                                "time": all_dates[t_idx],
                                "future_bars": 0,
                                "emphasis": r in (0.0, 0.5, 1.0, 1.5, 2.0),
                            }
                        )
                    elif 1 <= (t_idx - end_global) <= 8:
                        sq_time_lines.append(
                            {
                                "ratio": r,
                                "label": lbl,
                                "time": all_dates[end_global],
                                "future_bars": int(t_idx - end_global),
                                "emphasis": r in (1.0, 1.25, 1.5, 1.618, 2.0),
                            }
                        )

                diag_specs: list[tuple[str, int, float, int, float]] = [
                    ("primary", idx_a, sq_lo, idx_b, sq_hi),
                    ("primary", idx_a, sq_hi, idx_b, sq_lo),
                    ("diamond", idx_a, sq_mid, idx_mid, sq_hi),
                    ("diamond", idx_mid, sq_hi, idx_b, sq_mid),
                    ("diamond", idx_b, sq_mid, idx_mid, sq_lo),
                    ("diamond", idx_mid, sq_lo, idx_a, sq_mid),
                ]
                # Order diamond endpoints chronologically before sampling
                norm_specs: list[tuple[str, int, float, int, float]] = []
                for d_kind, i0, p0_d, i1, p1_d in diag_specs:
                    if i0 <= i1:
                        norm_specs.append((d_kind, i0, p0_d, i1, p1_d))
                    else:
                        norm_specs.append((d_kind, i1, p1_d, i0, p0_d))

                if has_mirror:
                    mir_end = idx_a + 2 * span
                    norm_specs.extend(
                        [
                            ("mirror", idx_b, sq_hi, mir_end, sq_lo),
                            ("mirror", idx_b, sq_lo, mir_end, sq_hi),
                            ("mirror_sub", idx_b, sq_hi, mir_end, sq_mid),
                            ("mirror_sub", idx_b, sq_lo, mir_end, sq_mid),
                        ]
                    )

                sq_diagonals: list[dict[str, Any]] = []
                for d_kind, i0, p0_d, i1, p1_d in norm_specs:
                    seg = _sample_log_segment(all_dates, visible_dates, i0, p0_d, i1, p1_d, vis_low, vis_high)
                    if seg is None:
                        continue
                    pts, proj_p = seg
                    sq_diagonals.append(
                        {
                            "kind": d_kind,
                            "points": pts,
                            "projected_price": proj_p,
                        }
                    )

                if sq_price_levels or sq_diagonals:
                    gann_square = {
                        "available": True,
                        "box_start_time": sq_start_time,
                        "box_end_time": all_dates[min(idx_b, end_global)],
                        "extended_end_time": sq_ext_end_time,
                        "price_low": round(sq_lo, 4),
                        "price_high": round(sq_hi, 4),
                        "span_bars": int(span),
                        "has_mirror": has_mirror,
                        "next_turn": next_turn,
                        "price_levels": sq_price_levels,
                        "time_lines": sq_time_lines,
                        "diagonals": sq_diagonals,
                    }

    anchor_summary = (
        f"6Y Macro Cycle: ${p_lo:.2f} ({t_lo}) ↔ ${p_hi:.2f} ({t_hi})"
        if is_up_cycle
        else f"6Y Macro Cycle: ${p_hi:.2f} ({t_hi}) ↔ ${p_lo:.2f} ({t_lo})"
    )

    return {
        "available": bool(horizontal_levels or fib_fans or gann_fans or channel_obj or gann_square),
        "anchor_summary": anchor_summary,
        "macro_fibs": {
            "horizontal_levels": horizontal_levels,
            "fib_fans": fib_fans,
            "channel": channel_obj,
        },
        "gann_fans": gann_fans,
        "gann_square": gann_square or {"available": False},
    }


def compute_macro_geometry_overlays(
    daily_df: pd.DataFrame,
    weekly_df: pd.DataFrame,
    daily_visible_dates: list[str],
    weekly_visible_dates: list[str],
) -> dict[str, dict[str, Any]]:
    """Compute shared Macro Fibs & Gann Fan overlays for both Daily and Weekly charts."""
    # Derive 6Y macro cycle anchors from Weekly when sufficient history exists; fallback to Daily for young IPOs
    if len(weekly_df) >= 20:
        anchors = _extract_macro_anchors(weekly_df, "weekly")
    else:
        anchors = _extract_macro_anchors(daily_df, "daily")

    if not anchors:
        return {"daily": {"available": False}, "weekly": {"available": False}}

    return {
        "daily": _project_geometry_to_timeframe(daily_df, daily_visible_dates, anchors),
        "weekly": _project_geometry_to_timeframe(weekly_df, weekly_visible_dates, anchors),
    }
