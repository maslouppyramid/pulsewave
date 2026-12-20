"""Strict Zero-Lookahead Walk-Forward Backtester for Package 1 (Elliott Wave).

Evaluates the EXACT same Package 1 decision engine across historical bar checkpoints
using ONLY candles <= t (zero future lookahead), executing entries at next bar open,
enforcing Echo Analysis close-based invalidation, and tracking both:
  1. Long Pullback Setups (A+ Setup, W2 Sweet Spot, W2 Reversing, W4 Support Hold)
  2. Bearish / Caution Warnings (Wave 5 Exhaustion, Wave B Trap)
"""

from __future__ import annotations

import bisect
import math
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd

from backend.resample import compute_atr, compute_ema, compute_macd, compute_rsi, compute_sma

LONG_BADGES = frozenset({"A+ Setup", "W2 Sweet Spot", "W2 Reversing", "W4 Support Hold", "W3 Breakout"})
WARNING_BADGES = frozenset({"W5 Exhaustion", "Wave B Trap"})


def spy_state_as_of(timeline: dict[str, Any], date: str) -> dict[str, Any]:
    """Use only daily SPY observations available by this signal bar."""
    dates = timeline["d_dates"]
    i = bisect.bisect_right(dates, date) - 1
    if i < 0:
        return {"above_200d": True, "sma50_gt_200d": True}
    if i == len(dates) - 1 and timeline.get("latest"):
        return timeline["latest"]
    return {
        "above_200d": bool(timeline["d_above_200"][i]),
        "sma50_gt_200d": bool(timeline["d_50_gt_200"][i]),
    }


def _point_in_time_ma_hierarchy(
    df: pd.DataFrame,
    timeframe: str,
    sma50: np.ndarray,
    sma200: np.ndarray,
    t: int,
) -> dict[str, float | None]:
    """Build a strictly causal (no-lookahead) MA hierarchy as of bar index t."""
    v50 = float(sma50[t]) if not np.isnan(sma50[t]) else None
    v200 = float(sma200[t]) if not np.isnan(sma200[t]) else None
    if timeframe == "weekly":
        return {
            "sma_50_d": None,
            "sma_200_d": None,
            "sma_50_w": v50,
            "sma_200_w": v200,
            "sma_50_m": None,
            "sma_200_m": None,
        }
    return {
        "sma_50_d": v50,
        "sma_200_d": v200,
        "sma_50_w": None,
        "sma_200_w": None,
        "sma_50_m": None,
        "sma_200_m": None,
    }


def run_walk_forward_backtest(
    df: pd.DataFrame,
    timeframe: str,
    sensitivity: str,
    allow_diagonal_overlap: bool,
    evaluate_fn: Callable[..., dict[str, Any]],
    htf_timeline: dict[str, Any] | None = None,
    spy_timeline: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run a strict point-in-time walk-forward backtest of Package 1 on historical OHLCV bars."""
    n = len(df)
    is_weekly = timeframe == "weekly"

    warmup = 45 if is_weekly else 140
    min_forward = 8 if is_weekly else 15
    step = 1 if is_weekly else 5
    max_lookback_bars = 240 if is_weekly else 520  # Cover full visible chart window (~2Y daily / ~4.5Y weekly)
    zig_window = 180 if is_weekly else 360  # Trailing window sufficient for local wave count at bar t
    long_horizon = 26 if is_weekly else 60
    eff_horizon = 2 * long_horizon  # 52w / 120d window for Chandelier ATR runner trail
    warn_horizon = 10 if is_weekly else 20

    atr_trail_mult = 3.0 if is_weekly else 2.5
    ignore_fib_target_on_runner = is_weekly

    if n < warmup + min_forward + 5:
        return _empty_backtest(timeframe, sensitivity)

    start_bar = max(warmup, n - max_lookback_bars)
    end_bar = n - min_forward

    opens = df["open"].to_numpy(dtype=float)
    highs = df["high"].to_numpy(dtype=float)
    lows = df["low"].to_numpy(dtype=float)
    closes = df["close"].to_numpy(dtype=float)
    dates = [idx.strftime("%Y-%m-%d") for idx in df.index]

    # Precompute strictly causal indicators ONCE (value at index t depends ONLY on bars <= t)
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
    atr_arr = atr_s.to_numpy(dtype=float)

    signals: list[dict[str, Any]] = []
    markers: list[dict[str, Any]] = []

    next_long_allowed_bar = start_bar
    next_warn_allowed_bar = start_bar
    sig_id = 0

    htf_dates: list[str] = list(htf_timeline.get("dates", [])) if htf_timeline else []
    htf_above_50: list[bool] = list(htf_timeline.get("above_50wma", [])) if htf_timeline else []
    htf_bearish: list[bool] = list(htf_timeline.get("weekly_bearish", [])) if htf_timeline else []

    for t in range(start_bar, end_bar, step):
        # Skip checkpoint if both long & warning cooldowns are still active
        if t < next_long_allowed_bar and t < next_warn_allowed_bar:
            continue

        # Strictly slice history <= t (ZERO lookahead!)
        w0 = max(0, t + 1 - zig_window)
        hist_df = df.iloc[w0 : t + 1]
        ma_h = _point_in_time_ma_hierarchy(df, timeframe, sma50_arr, sma200_arr, t)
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
            "ewo": ewo_arr[w0 : t + 1],
            "avg_vol20": avg_vol20_arr[w0 : t + 1],
        }

        htf_state: dict[str, bool] | None = None
        if not is_weekly and htf_dates:
            w_pos = bisect.bisect_right(htf_dates, dates[t]) - 1
            if w_pos >= 0:
                htf_state = {
                    "above_50wma": bool(htf_above_50[w_pos]),
                    "weekly_bearish": bool(htf_bearish[w_pos]),
                }
            else:
                htf_state = {"above_50wma": False, "weekly_bearish": False}

        eval_kwargs: dict[str, Any] = {
            "df": hist_df,
            "timeframe": timeframe,
            "sensitivity": sensitivity,
            "allow_diagonal_overlap": allow_diagonal_overlap,
            "ma_hierarchy": ma_h,
            "mtf_bullish_div": False,
            "include_history": False,
            "include_backtest": False,
            "precomp": precomp,
            "htf_state": htf_state,
        }
        if spy_timeline:
            eval_kwargs["spy_state"] = spy_state_as_of(spy_timeline, dates[t])

        snap = evaluate_fn(**eval_kwargs)

        badge = str(snap.get("badge", ""))
        status = str(snap.get("status", "neutral"))
        levels = snap.get("levels", {})
        inv = levels.get("invalidation")
        tgt_zone = levels.get("target_zone")
        tgt_primary = tgt_zone[0] if (isinstance(tgt_zone, list) and len(tgt_zone) >= 1) else levels.get("target")

        # ------------------------------------------------------------------
        # 1. Bullish Setup Entry Signal (Weekly: next-bar open; Daily: 1-bar buy-stop)
        # ------------------------------------------------------------------
        if (
            t >= next_long_allowed_bar
            and status == "bullish"
            and badge in LONG_BADGES
            and inv is not None
            and tgt_primary is not None
            and t + 1 < n
        ):
            inv_price = float(inv)
            tgt_price = float(tgt_primary)
            entry_idx = t + 1
            entry_valid = True

            if is_weekly:
                entry_price = float(opens[entry_idx])
            else:
                trigger_price = float(highs[t])
                open_next = float(opens[entry_idx])
                if open_next <= inv_price or float(highs[entry_idx]) <= trigger_price:
                    entry_valid = False
                    entry_price = 0.0
                else:
                    entry_price = max(open_next, trigger_price)

            if entry_valid and entry_price > inv_price * 1.02 and tgt_price > entry_price * 1.05:
                risk = entry_price - inv_price
                effective_target = tgt_price
                t1_price = (
                    (entry_price + 1.5 * risk)
                    if ignore_fib_target_on_runner
                    else min(effective_target, entry_price + 1.5 * risk)
                )
                max_exit_idx = min(n - 1, entry_idx + eff_horizon)

                scaled = False
                rem = 1.0
                realized_ret = 0.0
                realized_r = 0.0
                exit_idx = max_exit_idx
                outcome = "Horizon Exit"
                peak_high = entry_price
                trail_peak = entry_price  # Strictly causal peak updated AFTER stop checks on bar j
                trough_low = entry_price

                for j in range(entry_idx, max_exit_idx + 1):
                    if highs[j] > peak_high:
                        peak_high = float(highs[j])
                    if lows[j] < trough_low:
                        trough_low = float(lows[j])

                    if scaled:
                        prev_atr = float(atr_arr[j - 1]) if (j > 0 and not np.isnan(atr_arr[j - 1])) else math.nan
                        if not math.isnan(prev_atr):
                            trail_stop = max(entry_price, trail_peak - atr_trail_mult * prev_atr)
                        else:
                            trail_stop = entry_price
                        if closes[j] < trail_stop:
                            c_j = float(closes[j])
                            realized_ret += rem * (c_j / entry_price - 1.0) * 100.0
                            realized_r += rem * ((c_j - entry_price) / max(risk, 1e-9))
                            exit_idx = j
                            outcome = "Runner Trail Stop" if trail_stop > entry_price * 1.0001 else "Breakeven Stop"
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
                        if (
                            (not ignore_fib_target_on_runner)
                            and highs[j] >= effective_target
                            and t1_price >= effective_target * 0.999
                        ):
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

                    if (not ignore_fib_target_on_runner) and highs[j] >= effective_target:
                        realized_ret += rem * (effective_target / entry_price - 1.0) * 100.0
                        realized_r += rem * ((effective_target - entry_price) / max(risk, 1e-9))
                        exit_idx = j
                        outcome = "Target Hit"
                        rem = 0.0
                        break

                    if highs[j] > trail_peak:
                        trail_peak = float(highs[j])

                if rem > 0.0:
                    c_end = float(closes[max_exit_idx])
                    realized_ret += rem * (c_end / entry_price - 1.0) * 100.0
                    realized_r += rem * ((c_end - entry_price) / max(risk, 1e-9))
                    if scaled:
                        outcome = "Partial + Horizon"

                ret_pct = realized_ret
                r_mult = realized_r
                blended_exit_price = entry_price * (1.0 + ret_pct / 100.0)
                mfe_pct = (peak_high / entry_price - 1.0) * 100.0
                mae_pct = (trough_low / entry_price - 1.0) * 100.0
                won = ret_pct > 0.0

                sig_id += 1
                signals.append(
                    {
                        "id": sig_id,
                        "kind": "long",
                        "signal_date": dates[t],
                        "entry_date": dates[entry_idx],
                        "exit_date": dates[exit_idx],
                        "badge": badge,
                        "entry_price": round(entry_price, 2),
                        "invalidation": round(inv_price, 2),
                        "target": round(effective_target, 2),
                        "exit_price": round(blended_exit_price, 2),
                        "return_pct": round(ret_pct, 1),
                        "r_multiple": round(r_mult, 2),
                        "mfe_pct": round(mfe_pct, 1),
                        "mae_pct": round(mae_pct, 1),
                        "outcome": outcome,
                        "won": won,
                        "bars_held": int(exit_idx - entry_idx + 1),
                    }
                )
                markers.append(
                    {
                        "time": dates[entry_idx],
                        "position": "belowBar",
                        "color": "#10b981" if won else "#ef4444",
                        "shape": "arrowUp",
                        "text": f"{'✓' if won else '✗'} {badge.split()[0]} {ret_pct:+.0f}%",
                    }
                )
                # Prevent overlapping signals until this trade resolves (plus small cooldown)
                next_long_allowed_bar = exit_idx + (2 if is_weekly else 6)
                continue

        # ------------------------------------------------------------------
        # 2. Caution / Bearish Warning Signal (Wave 5 Exhaustion / Wave B Trap)
        # ------------------------------------------------------------------
        if t >= next_warn_allowed_bar and status == "bearish" and badge in WARNING_BADGES and t + 1 < n:
            warn_price = float(closes[t])
            max_exit_idx = min(n - 1, t + warn_horizon)
            fwd_lows = lows[t + 1 : max_exit_idx + 1]
            fwd_closes = closes[t + 1 : max_exit_idx + 1]
            if len(fwd_lows) == 0:
                continue
            min_fwd_low = float(np.min(fwd_lows))
            end_close = float(fwd_closes[-1])
            max_drop_pct = (min_fwd_low / warn_price - 1.0) * 100.0
            end_ret_pct = (end_close / warn_price - 1.0) * 100.0
            accurate = (max_drop_pct <= -8.0) or (end_ret_pct <= -3.0)

            sig_id += 1
            signals.append(
                {
                    "id": sig_id,
                    "kind": "warning",
                    "signal_date": dates[t],
                    "entry_date": dates[t],
                    "exit_date": dates[max_exit_idx],
                    "badge": badge,
                    "entry_price": round(warn_price, 2),
                    "invalidation": round(float(inv), 2) if inv is not None else None,
                    "target": None,
                    "exit_price": round(end_close, 2),
                    "return_pct": round(end_ret_pct, 1),
                    "r_multiple": None,
                    "mfe_pct": round(-max_drop_pct, 1),  # Max drawdown avoided
                    "mae_pct": None,
                    "outcome": "Avoided Drop" if accurate else "False Warning",
                    "won": accurate,
                    "bars_held": int(max_exit_idx - t),
                }
            )
            markers.append(
                {
                    "time": dates[t],
                    "position": "aboveBar",
                    "color": "#f59e0b" if accurate else "#64748b",
                    "shape": "arrowDown",
                    "text": f"{'⚠' if accurate else '○'} {badge.split()[0]} {max_drop_pct:.0f}%",
                }
            )
            next_warn_allowed_bar = t + (6 if is_weekly else 18)

    longs = [s for s in signals if s["kind"] == "long"]
    warns = [s for s in signals if s["kind"] == "warning"]

    long_wins = sum(1 for s in longs if s["won"])
    long_losses = len(longs) - long_wins
    win_rate = round((long_wins / len(longs)) * 100.0, 1) if longs else None
    avg_ret = round(float(np.mean([s["return_pct"] for s in longs])), 1) if longs else None
    avg_r = round(float(np.mean([s["r_multiple"] for s in longs])), 2) if longs else None
    avg_mfe = round(float(np.mean([s["mfe_pct"] for s in longs])), 1) if longs else None
    avg_mae = round(float(np.mean([s["mae_pct"] for s in longs])), 1) if longs else None

    gross_win = sum(s["return_pct"] for s in longs if s["return_pct"] > 0)
    gross_loss = abs(sum(s["return_pct"] for s in longs if s["return_pct"] < 0))
    profit_factor = (
        round(gross_win / gross_loss, 2)
        if gross_loss > 0
        else (99.0 if gross_win > 0 else None)
    )

    warn_acc = sum(1 for s in warns if s["won"])
    warn_acc_pct = round((warn_acc / len(warns)) * 100.0, 1) if warns else None
    avg_drop_avoided = round(float(np.mean([s["mfe_pct"] for s in warns])), 1) if warns else None

    methodology = (
        "Zero-lookahead walk-forward (Weekly v1.2 — SPY 50>200 DMA + EWO W4 + W3 POR): "
        "next-bar open entry, 33% @ +1.5R partial + 3.0x ATR(14) Chandelier uncapped runner."
        if is_weekly
        else "Zero-lookahead walk-forward (Daily v1.1 — SPY>=200D + 1-bar buy-stop): "
        "entry > signal high, 33% @ +1.5R partial + 2.5x ATR(14) Chandelier runner to Fib target."
    )

    return {
        "methodology": methodology,
        "window_start": dates[start_bar],
        "window_end": dates[end_bar - 1],
        "summary": {
            "long_trades": len(longs),
            "long_wins": long_wins,
            "long_losses": long_losses,
            "win_rate_pct": win_rate,
            "avg_return_pct": avg_ret,
            "avg_r": avg_r,
            "profit_factor": profit_factor,
            "avg_mfe_pct": avg_mfe,
            "avg_mae_pct": avg_mae,
            "warning_signals": len(warns),
            "warnings_accurate": warn_acc,
            "warning_accuracy_pct": warn_acc_pct,
            "avg_drawdown_avoided_pct": avg_drop_avoided,
        },
        "signals": list(reversed(signals)),  # Most recent first for Signal Inspector table
        "markers": markers,
    }


def _empty_backtest(timeframe: str, sensitivity: str) -> dict[str, Any]:
    _ = (timeframe, sensitivity)
    return {
        "methodology": "Insufficient historical bars for walk-forward backtest.",
        "window_start": None,
        "window_end": None,
        "summary": {
            "long_trades": 0,
            "long_wins": 0,
            "long_losses": 0,
            "win_rate_pct": None,
            "avg_return_pct": None,
            "avg_r": None,
            "profit_factor": None,
            "avg_mfe_pct": None,
            "avg_mae_pct": None,
            "warning_signals": 0,
            "warnings_accurate": 0,
            "warning_accuracy_pct": None,
            "avg_drawdown_avoided_pct": None,
        },
        "signals": [],
        "markers": [],
    }
