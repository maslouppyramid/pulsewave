"""PulseWave EOD Analysis Pipeline Orchestrator (Phase 1: Daily & Weekly, Packages 1 & 6)."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.fetch_tiingo import (
    BENCHMARK_TICKER,
    fetch_universe_eod,
    generate_demo_universe,
    load_watchlist,
)
from backend.packages.pkg1_elliott_wave import analyze_elliott_wave
from backend.packages.pkg6_relative_strength import analyze_relative_strength
from backend.resample import compute_ma_hierarchy, resample_ohlcv

ACTIVE_TIMEFRAMES = ("daily", "weekly")
CHART_BAR_LIMITS = {"daily": 520, "weekly": 260}


def _df_to_candles(df: pd.DataFrame, limit: int) -> list[dict[str, Any]]:
    sub = df.tail(limit)
    out: list[dict[str, Any]] = []
    for idx, row in sub.iterrows():
        out.append(
            {
                "time": idx.strftime("%Y-%m-%d"),
                "open": round(float(row["open"]), 4),
                "high": round(float(row["high"]), 4),
                "low": round(float(row["low"]), 4),
                "close": round(float(row["close"]), 4),
                "volume": round(float(row["volume"])),
            }
        )
    return out


def _trim_overlay_series(overlays: dict[str, Any], min_time: str) -> dict[str, Any]:
    """Keep overlay line/marker points within the rendered candle window."""
    trimmed = dict(overlays)
    for key in (
        "ema_50",
        "ema_200",
        "ema_9",
        "ema_21",
        "rs_line",
        "rs_ma",
        "mansfield_rs",
        "zigzag",
        "past_zigzag",
        "active_zigzag",
    ):
        if key in trimmed and isinstance(trimmed[key], list):
            trimmed[key] = [pt for pt in trimmed[key] if pt.get("time", "") >= min_time]
    for mkey in ("markers", "past_markers", "backtest_markers"):
        if mkey in trimmed and isinstance(trimmed[mkey], list):
            trimmed[mkey] = [m for m in trimmed[mkey] if m.get("time", "") >= min_time]
    return trimmed


def _trim_pkg_payload(pkg_dict: dict[str, Any], min_time: str) -> dict[str, Any]:
    pkg_dict["overlays"] = _trim_overlay_series(pkg_dict.get("overlays", {}), min_time)
    if pkg_dict.get("variants"):
        for vdata in pkg_dict["variants"].values():
            vdata["overlays"] = _trim_overlay_series(vdata.get("overlays", {}), min_time)
    return pkg_dict


def run_pipeline(
    watchlist_path: Path = ROOT_DIR / "watchlist.json",
    output_dir: Path = ROOT_DIR / "frontend" / "public" / "data",
    years: int = 6,
    demo: bool = False,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Execute the full PulseWave EOD pipeline and emit index.json + per-ticker JSON files."""
    tickers = load_watchlist(watchlist_path)
    cache_dir = ROOT_DIR / "backend" / ".cache"

    if demo:
        raw_universe = generate_demo_universe(tickers, years=years)
        data_source = "demo_synthetic"
    else:
        raw_universe = fetch_universe_eod(
            tickers,
            years=years,
            cache_dir=cache_dir,
            force_refresh=force_refresh,
        )
        data_source = "tiingo"

    spy_daily = raw_universe[BENCHMARK_TICKER]
    spy_by_tf = {
        "daily": resample_ohlcv(spy_daily, "daily"),
        "weekly": resample_ohlcv(spy_daily, "weekly"),
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    ticker_payloads: dict[str, dict[str, Any]] = {}
    rs_rankings: dict[str, list[tuple[str, float]]] = {tf: [] for tf in ACTIVE_TIMEFRAMES}

    for symbol in tickers:
        daily_df = raw_universe[symbol]
        weekly_df = resample_ohlcv(daily_df, "weekly")
        monthly_df = resample_ohlcv(daily_df, "monthly")
        ma_hierarchy = compute_ma_hierarchy(daily_df, weekly_df, monthly_df)

        latest_close = round(float(daily_df["close"].iloc[-1]), 4)
        prev_close = float(daily_df["close"].iloc[-2]) if len(daily_df) >= 2 else latest_close
        change_pct = round(((latest_close / prev_close) - 1.0) * 100.0, 2) if prev_close > 0 else 0.0
        last_date = daily_df.index[-1].strftime("%Y-%m-%d")

        tf_map: dict[str, Any] = {}
        for tf, df in (("daily", daily_df), ("weekly", weekly_df)):
            candles = _df_to_candles(df, CHART_BAR_LIMITS[tf])
            min_time = candles[0]["time"] if candles else "1900-01-01"

            pkg1 = analyze_elliott_wave(
                df=df,
                timeframe=tf,
                ma_hierarchy=ma_hierarchy,
                weekly_df=weekly_df if tf == "daily" else None,
            ).model_dump()
            pkg1 = _trim_pkg_payload(pkg1, min_time)

            pkg6 = analyze_relative_strength(
                df=df,
                spy_df=spy_by_tf[tf],
                timeframe=tf,
            ).model_dump()
            pkg6 = _trim_pkg_payload(pkg6, min_time)

            rs_rankings[tf].append((symbol, float(pkg6.get("metrics", {}).get("rs_score_raw", 0.0))))

            packages = {
                "pkg1_elliott_wave": pkg1,
                "pkg6_relative_strength": pkg6,
            }
            bullish_count = sum(1 for p in packages.values() if p["status"] == "bullish")
            tf_map[tf] = {
                "candles": candles,
                "confluence": {
                    "bullish": bullish_count,
                    "total": len(packages),
                },
                "packages": packages,
            }

        ticker_payloads[symbol] = {
            "ticker": symbol,
            "data_source": data_source,
            "last_bar_date": last_date,
            "price": latest_close,
            "change_pct": change_pct,
            "ma_hierarchy": ma_hierarchy,
            "timeframes": tf_map,
        }

    # Inject watchlist-wide RS rank & percentile into every ticker's Package 6 metrics
    for tf in ACTIVE_TIMEFRAMES:
        ranked = sorted(rs_rankings[tf], key=lambda item: item[1], reverse=True)
        total_n = max(1, len(ranked))
        for pos, (sym, _) in enumerate(ranked, start=1):
            pkg6 = ticker_payloads[sym]["timeframes"][tf]["packages"]["pkg6_relative_strength"]
            pct = round(((total_n - pos) / max(1, total_n - 1)) * 99 + 1) if total_n > 1 else 99
            pkg6["metrics"]["rs_rank"] = pos
            pkg6["metrics"]["rs_rank_total"] = total_n
            pkg6["metrics"]["rs_percentile"] = pct

    # Write per-ticker JSON files and build index.json
    index_rows: list[dict[str, Any]] = []
    for symbol in tickers:
        payload = ticker_payloads[symbol]
        (output_dir / f"{symbol}.json").write_text(
            json.dumps(payload, separators=(",", ":")),
            encoding="utf-8",
        )

        tf_summary: dict[str, Any] = {}
        for tf in ACTIVE_TIMEFRAMES:
            tf_data = payload["timeframes"][tf]
            p1 = tf_data["packages"]["pkg1_elliott_wave"]
            p6 = tf_data["packages"]["pkg6_relative_strength"]
            bt_sum = (p1.get("backtest") or {}).get("summary") or {}
            tf_summary[tf] = {
                "confluence": tf_data["confluence"],
                "a_plus_setup": bool(p1.get("a_plus_setup", False)),
                "wave_phase": p1.get("wave_phase"),
                "rs_rank": p6.get("metrics", {}).get("rs_rank"),
                "mansfield_rs": p6.get("metrics", {}).get("mansfield_rs"),
                "dist_52w_high_pct": p6.get("metrics", {}).get("dist_52w_high_pct"),
                "pkg1_backtest": {
                    "long_trades": bt_sum.get("long_trades", 0),
                    "win_rate_pct": bt_sum.get("win_rate_pct"),
                    "avg_r": bt_sum.get("avg_r"),
                    "warning_signals": bt_sum.get("warning_signals", 0),
                    "warning_accuracy_pct": bt_sum.get("warning_accuracy_pct"),
                },
                "packages": {
                    "pkg1_elliott_wave": {
                        "status": p1["status"],
                        "badge": p1["badge"],
                        "a_plus_setup": bool(p1.get("a_plus_setup", False)),
                    },
                    "pkg6_relative_strength": {
                        "status": p6["status"],
                        "badge": p6["badge"],
                        "rs_rank": p6.get("metrics", {}).get("rs_rank"),
                    },
                },
            }

        index_rows.append(
            {
                "ticker": symbol,
                "price": payload["price"],
                "change_pct": payload["change_pct"],
                "last_bar_date": payload["last_bar_date"],
                "timeframes": tf_summary,
            }
        )

    index_doc = {
        "generated_at": datetime.now(UTC).isoformat(),
        "data_source": data_source,
        "phase": 1,
        "benchmark": BENCHMARK_TICKER,
        "watchlist": tickers,
        "eligible_packages": {
            "daily": ["pkg1_elliott_wave", "pkg6_relative_strength"],
            "weekly": ["pkg1_elliott_wave", "pkg6_relative_strength"],
            "monthly": [],
        },
        "tickers": index_rows,
    }
    (output_dir / "index.json").write_text(json.dumps(index_doc, indent=2), encoding="utf-8")
    return index_doc


def main() -> None:
    parser = argparse.ArgumentParser(description="Run PulseWave EOD technical analysis pipeline.")
    parser.add_argument("--watchlist", type=Path, default=ROOT_DIR / "watchlist.json")
    parser.add_argument("--output-dir", type=Path, default=ROOT_DIR / "frontend" / "public" / "data")
    parser.add_argument("--years", type=int, default=6)
    parser.add_argument("--demo", action="store_true", help="Use deterministic synthetic demo OHLCV data.")
    parser.add_argument("--force-refresh", action="store_true", help="Bypass daily Tiingo file cache.")
    args = parser.parse_args()

    doc = run_pipeline(
        watchlist_path=args.watchlist,
        output_dir=args.output_dir,
        years=args.years,
        demo=args.demo,
        force_refresh=args.force_refresh,
    )
    print(
        f"PulseWave pipeline complete ({doc['data_source']}): "
        f"{len(doc['tickers'])} tickers written to {args.output_dir}"
    )


if __name__ == "__main__":
    main()
