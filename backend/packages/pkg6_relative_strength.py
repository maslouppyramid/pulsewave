"""Package 6 — Relative Strength & Leadership (vs. SPY benchmark).

Calculates:
- Normalized Relative Strength line (ticker / SPY) and its 50-period MA
- Mansfield Relative Strength ((RS / SMA(RS, 52W)) - 1) * 100
- Distance from 52-Week High
- 1M / 3M / 6M excess return vs SPY
- Watchlist-wide Relative Strength rank (populated across the universe in run_pipeline)
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from backend.packages.base import CommentaryBlock, Levels, PackageResult, RuleCheck, StatusType


def analyze_relative_strength(
    df: pd.DataFrame,
    spy_df: pd.DataFrame,
    timeframe: str = "daily",
) -> PackageResult:
    """Evaluate institutional Relative Strength & Leadership against SPY."""
    aligned = pd.DataFrame(
        {
            "close": df["close"],
            "high": df["high"],
            "spy_close": spy_df["close"],
        }
    ).dropna()

    if len(aligned) < 25:
        return PackageResult(
            package_id="pkg6_relative_strength",
            package_num=6,
            name="Relative Strength & Leadership",
            status="neutral",
            badge="Insufficient Data",
            title="Insufficient History for Relative Strength",
            summary="Fewer than 25 overlapping bars with SPY benchmark.",
        )

    is_weekly = timeframe.lower() == "weekly"
    mansfield_win = 52 if is_weekly else 252
    eff_win = min(mansfield_win, max(20, len(aligned) - 5))
    ma_rs_win = 10 if is_weekly else 50
    w52_bars = 52 if is_weekly else 252
    ret_1m_bars = 4 if is_weekly else 21
    ret_3m_bars = 13 if is_weekly else 63
    ret_6m_bars = 26 if is_weekly else 126

    rs_raw = aligned["close"] / aligned["spy_close"]
    base_rs = float(rs_raw.iloc[0]) if float(rs_raw.iloc[0]) > 0 else 1.0
    rs_norm = (rs_raw / base_rs) * 100.0
    rs_ma = rs_norm.rolling(window=ma_rs_win, min_periods=min(ma_rs_win, len(rs_norm))).mean()

    rs_base_sma = rs_raw.rolling(window=eff_win, min_periods=min(eff_win, len(rs_raw))).mean()
    mansfield = ((rs_raw / rs_base_sma) - 1.0) * 100.0

    latest_close = float(aligned["close"].iloc[-1])
    high_52w = float(aligned["high"].tail(w52_bars).max())
    low_52w = float(aligned["close"].tail(w52_bars).min())
    dist_52w_pct = ((latest_close / high_52w) - 1.0) * 100.0 if high_52w > 0 else 0.0

    latest_mansfield = float(mansfield.dropna().iloc[-1]) if not mansfield.dropna().empty else 0.0
    prev_mansfield = float(mansfield.dropna().iloc[-5]) if len(mansfield.dropna()) >= 5 else latest_mansfield
    latest_rs = float(rs_norm.iloc[-1])
    latest_rs_ma = float(rs_ma.dropna().iloc[-1]) if not rs_ma.dropna().empty else latest_rs
    rs_ma_rising = bool(len(rs_ma.dropna()) >= 5 and rs_ma.dropna().iloc[-1] > rs_ma.dropna().iloc[-5])

    def _excess_ret(bars: int) -> float | None:
        if len(aligned) <= bars:
            return None
        tk_r = (aligned["close"].iloc[-1] / aligned["close"].iloc[-1 - bars] - 1.0) * 100.0
        sp_r = (aligned["spy_close"].iloc[-1] / aligned["spy_close"].iloc[-1 - bars] - 1.0) * 100.0
        return round(float(tk_r - sp_r), 2)

    alpha_1m = _excess_ret(ret_1m_bars)
    alpha_3m = _excess_ret(ret_3m_bars)
    alpha_6m = _excess_ret(ret_6m_bars)

    rs_high_52w = float(rs_norm.tail(w52_bars).max())
    near_rs_high = latest_rs >= rs_high_52w * 0.92

    rules = [
        RuleCheck(
            label="Mansfield Relative Strength > 0 (Outperforming SPY baseline)",
            passed=latest_mansfield > 0.0,
            detail=f"Mansfield RS = {latest_mansfield:+.2f} (5-bar delta {latest_mansfield - prev_mansfield:+.2f})",
        ),
        RuleCheck(
            label=f"RS Line above {ma_rs_win}-period RS Moving Average",
            passed=latest_rs > latest_rs_ma,
            detail=f"RS={latest_rs:.1f} vs MA={latest_rs_ma:.1f} ({'rising' if rs_ma_rising else 'flattening/falling'})",
        ),
        RuleCheck(
            label="3-Month Excess Return vs SPY Positive",
            passed=(alpha_3m is not None and alpha_3m > 0.0),
            detail=f"3M alpha vs SPY: {alpha_3m:+.1f}%" if alpha_3m is not None else "Insufficient 3M history",
        ),
        RuleCheck(
            label="Within 18% of 52-Week High (Institutional Leadership)",
            passed=dist_52w_pct >= -18.0,
            detail=f"{dist_52w_pct:.1f}% from 52W High (${high_52w:.2f})",
        ),
        RuleCheck(
            label="RS Line Near/Making 52-Week Relative Highs",
            passed=near_rs_high,
            detail=f"RS at {(latest_rs/rs_high_52w*100.0):.1f}% of 52W RS High" if rs_high_52w > 0 else "N/A",
        ),
    ]
    passed_count = sum(1 for r in rules if r.passed)

    status: StatusType
    if passed_count >= 4 or (latest_mansfield > 8.0 and latest_rs > latest_rs_ma):
        status = "bullish"
        badge = f"RS +{latest_mansfield:.0f}" if latest_mansfield >= 10 else "RS Leader"
        title = "Institutional Relative Strength Leader vs SPY"
        summary = (
            f"Outperforming SPY with Mansfield RS at {latest_mansfield:+.1f} and trading {abs(dist_52w_pct):.1f}% "
            f"below its 52-week high (${high_52w:.2f})."
        )
    elif passed_count <= 1 or latest_mansfield < -8.0:
        status = "bearish"
        badge = f"RS {latest_mansfield:.0f}"
        title = "Relative Strength Laggard vs SPY"
        summary = (
            f"Underperforming SPY (Mansfield RS {latest_mansfield:+.1f}, {dist_52w_pct:.1f}% off 52W high). "
            "Prioritize stronger relative leaders for capital allocation."
        )
    else:
        status = "neutral"
        badge = "RS Improving" if latest_mansfield > prev_mansfield else "RS Neutral"
        title = "Transitional Relative Strength vs SPY"
        summary = (
            f"Mansfield RS sits at {latest_mansfield:+.1f} ({'improving' if latest_mansfield > prev_mansfield else 'softening'}) "
            f"with {passed_count}/5 leadership criteria met."
        )

    def _pts(series: pd.Series) -> list[dict[str, Any]]:
        return [{"time": idx.strftime("%Y-%m-%d"), "value": round(float(val), 3)} for idx, val in series.dropna().items()]

    commentary = CommentaryBlock(
        phase_label="Relative Strength Capital Allocation",
        reminder="Focus capital on tickers showing positive Mansfield RS and rising RS lines ahead of SPY breakouts.",
        warning="Avoid allocating core size to deep laggards unless backed by a confirmed Wave 2 / Wyckoff base reversal." if status == "bearish" else None,
        action_plan=[
            f"Current 52W High anchor: ${high_52w:.2f} ({dist_52w_pct:.1f}% away).",
            (f"1M / 3M / 6M Excess Return vs SPY: "
            f"{f'{alpha_1m:+.1f}%' if alpha_1m is not None else 'N/A'} / "
            f"{f'{alpha_3m:+.1f}%' if alpha_3m is not None else 'N/A'} / "
            f"{f'{alpha_6m:+.1f}%' if alpha_6m is not None else 'N/A'}."),
            "Watch for RS line breaking out to new highs before price breaks resistance.",
        ],
    )

    return PackageResult(
        package_id="pkg6_relative_strength",
        package_num=6,
        name="Relative Strength & Leadership",
        status=status,
        badge=badge,
        title=title,
        summary=summary,
        levels=Levels(
            target=round(high_52w, 2),
            support=round(low_52w, 2),
            invalidation=round(low_52w, 2),
            invalidation_basis="close",
        ),
        rules=rules,
        metrics={
            "mansfield_rs": round(latest_mansfield, 2),
            "mansfield_delta_5": round(latest_mansfield - prev_mansfield, 2),
            "rs_line": round(latest_rs, 2),
            "rs_ma": round(latest_rs_ma, 2),
            "dist_52w_high_pct": round(dist_52w_pct, 2),
            "high_52w": round(high_52w, 2),
            "alpha_1m": alpha_1m,
            "alpha_3m": alpha_3m,
            "alpha_6m": alpha_6m,
            "rs_score_raw": round(latest_mansfield + (alpha_3m or 0.0) * 0.35 + dist_52w_pct * 0.25, 2),
        },
        commentary=commentary,
        overlays={
            "rs_line": _pts(rs_norm),
            "rs_ma": _pts(rs_ma),
            "mansfield_rs": _pts(mansfield),
            "price_lines": [
                {
                    "price": round(high_52w, 2),
                    "title": "52W High",
                    "color": "#38bdf8",
                    "lineStyle": "dotted",
                }
            ],
        },
    )
