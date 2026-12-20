"""PulseWave EOD Analysis Pipeline Orchestrator (Categorized Watchlist, Parallel Engine, Per-Group Backtest Stats)."""

from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.fetch_tiingo import (
    BENCHMARK_TICKER,
    CacheWarmupPending,
    fetch_universe_eod,
    generate_demo_universe,
    load_watchlist_groups,
)
from backend.packages.macro_geometry import compute_macro_geometry_overlays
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


def _analyze_single_ticker(args: tuple[str, pd.DataFrame, dict[str, pd.DataFrame], str]) -> tuple[str, dict[str, Any]]:
    """Worker function analyzing one ticker across Daily & Weekly timeframes."""
    symbol, daily_df, spy_by_tf, data_source = args
    weekly_df = resample_ohlcv(daily_df, "weekly")
    monthly_df = resample_ohlcv(daily_df, "monthly")
    ma_hierarchy = compute_ma_hierarchy(daily_df, weekly_df, monthly_df)

    latest_close = round(float(daily_df["close"].iloc[-1]), 4)
    prev_close = float(daily_df["close"].iloc[-2]) if len(daily_df) >= 2 else latest_close
    change_pct = round(((latest_close / prev_close) - 1.0) * 100.0, 2) if prev_close > 0 else 0.0
    last_date = daily_df.index[-1].strftime("%Y-%m-%d")

    candles_by_tf = {
        "daily": _df_to_candles(daily_df, CHART_BAR_LIMITS["daily"]),
        "weekly": _df_to_candles(weekly_df, CHART_BAR_LIMITS["weekly"]),
    }
    macro_geom_by_tf = compute_macro_geometry_overlays(
        daily_df=daily_df,
        weekly_df=weekly_df,
        daily_visible_dates=[c["time"] for c in candles_by_tf["daily"]],
        weekly_visible_dates=[c["time"] for c in candles_by_tf["weekly"]],
    )

    tf_map: dict[str, Any] = {}
    for tf, df in (("daily", daily_df), ("weekly", weekly_df)):
        candles = candles_by_tf[tf]
        min_time = candles[0]["time"] if candles else "1900-01-01"

        pkg1 = analyze_elliott_wave(
            df=df,
            timeframe=tf,
            ma_hierarchy=ma_hierarchy,
            weekly_df=weekly_df if tf == "daily" else None,
            spy_df=spy_by_tf["daily"],
        ).model_dump()
        pkg1 = _trim_pkg_payload(pkg1, min_time)

        pkg6 = analyze_relative_strength(
            df=df,
            spy_df=spy_by_tf[tf],
            timeframe=tf,
        ).model_dump()
        pkg6 = _trim_pkg_payload(pkg6, min_time)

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
            "shared_overlays": {
                "macro_geometry": macro_geom_by_tf[tf],
            },
            "packages": packages,
        }

    payload = {
        "ticker": symbol,
        "data_source": data_source,
        "last_bar_date": last_date,
        "price": latest_close,
        "change_pct": change_pct,
        "ma_hierarchy": ma_hierarchy,
        "timeframes": tf_map,
    }
    return symbol, payload


def _aggregate_backtest_signals(signals: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute portfolio/category walk-forward backtest statistics across a list of signals."""
    longs = [s for s in signals if s.get("kind") == "long"]
    warns = [s for s in signals if s.get("kind") == "warning"]

    long_wins = sum(1 for s in longs if s.get("won"))
    win_rate = round((long_wins / len(longs)) * 100.0, 1) if longs else None
    avg_ret = round(float(np.mean([s["return_pct"] for s in longs])), 1) if longs else None
    r_vals = [s["r_multiple"] for s in longs if s.get("r_multiple") is not None]
    avg_r = round(float(np.mean(r_vals)), 2) if r_vals else None
    gross_win = sum(s["return_pct"] for s in longs if s["return_pct"] > 0)
    gross_loss = abs(sum(s["return_pct"] for s in longs if s["return_pct"] < 0))
    pf = round(gross_win / gross_loss, 2) if gross_loss > 0 else (99.0 if gross_win > 0 else None)

    warn_acc = sum(1 for s in warns if s.get("won"))
    warn_acc_pct = round((warn_acc / len(warns)) * 100.0, 1) if warns else None

    return {
        "long_trades": len(longs),
        "long_wins": long_wins,
        "win_rate_pct": win_rate,
        "avg_return_pct": avg_ret,
        "avg_r": avg_r,
        "profit_factor": pf,
        "warning_signals": len(warns),
        "warnings_accurate": warn_acc,
        "warning_accuracy_pct": warn_acc_pct,
    }


def run_pipeline(
    watchlist_path: Path = ROOT_DIR / "watchlist.json",
    output_dir: Path = ROOT_DIR / "frontend" / "public" / "data",
    years: int = 6,
    demo: bool = False,
    force_refresh: bool = False,
    max_fetches: int | None = None,
) -> dict[str, Any]:
    """Execute the full PulseWave EOD pipeline and emit index.json + per-ticker JSON files."""
    groups = load_watchlist_groups(watchlist_path)
    tickers: list[str] = []
    ticker_group_map: dict[str, tuple[str, str]] = {}
    for g in groups:
        gid = str(g["id"])
        gname = str(g["name"])
        for sym in g["tickers"]:  # type: ignore[union-attr]
            if sym not in ticker_group_map:
                ticker_group_map[sym] = (gid, gname)
                tickers.append(sym)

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
            max_fetches=max_fetches,
        )
        data_source = "tiingo"

    spy_daily = raw_universe[BENCHMARK_TICKER]
    spy_by_tf = {
        "daily": resample_ohlcv(spy_daily, "daily"),
        "weekly": resample_ohlcv(spy_daily, "weekly"),
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    work_items = [(sym, raw_universe[sym], spy_by_tf, data_source) for sym in tickers]

    ticker_payloads: dict[str, dict[str, Any]] = {}
    workers = min(len(work_items), os.cpu_count() or 2)
    if workers > 1 and len(work_items) > 4:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for sym, payload in pool.map(_analyze_single_ticker, work_items):
                ticker_payloads[sym] = payload
    else:
        for item in work_items:
            sym, payload = _analyze_single_ticker(item)
            ticker_payloads[sym] = payload

    # Inject watchlist-wide RS rank & percentile into every ticker's Package 6 metrics
    for tf in ACTIVE_TIMEFRAMES:
        rs_scores = [
            (
                sym,
                float(
                    ticker_payloads[sym]["timeframes"][tf]["packages"]["pkg6_relative_strength"]
                    .get("metrics", {})
                    .get("rs_score_raw", 0.0)
                ),
            )
            for sym in tickers
        ]
        ranked = sorted(rs_scores, key=lambda item: item[1], reverse=True)
        total_n = max(1, len(ranked))
        for pos, (sym, _) in enumerate(ranked, start=1):
            pkg6 = ticker_payloads[sym]["timeframes"][tf]["packages"]["pkg6_relative_strength"]
            pct = round(((total_n - pos) / max(1, total_n - 1)) * 99 + 1) if total_n > 1 else 99
            pkg6["metrics"]["rs_rank"] = pos
            pkg6["metrics"]["rs_rank_total"] = total_n
            pkg6["metrics"]["rs_percentile"] = pct

    # Compute portfolio-wide and per-group walk-forward backtest aggregates (medium_strict)
    backtest_aggregates: dict[str, dict[str, Any]] = {}
    for tf in ACTIVE_TIMEFRAMES:
        all_sigs: list[dict[str, Any]] = []
        by_group: dict[str, list[dict[str, Any]]] = {str(g["id"]): [] for g in groups}
        for sym in tickers:
            p1 = ticker_payloads[sym]["timeframes"][tf]["packages"]["pkg1_elliott_wave"]
            sigs = (p1.get("backtest") or {}).get("signals") or []
            all_sigs.extend(sigs)
            gid, _ = ticker_group_map[sym]
            by_group[gid].extend(sigs)
        backtest_aggregates[tf] = {
            "all": _aggregate_backtest_signals(all_sigs),
            "by_group": {gid: _aggregate_backtest_signals(slist) for gid, slist in by_group.items()},
        }

    # Write per-ticker JSON files and build index.json
    index_rows: list[dict[str, Any]] = []
    for symbol in tickers:
        payload = ticker_payloads[symbol]
        gid, gname = ticker_group_map[symbol]
        payload["group_id"] = gid
        payload["group_name"] = gname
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
                    "long_wins": bt_sum.get("long_wins", 0),
                    "win_rate_pct": bt_sum.get("win_rate_pct"),
                    "avg_return_pct": bt_sum.get("avg_return_pct"),
                    "avg_r": bt_sum.get("avg_r"),
                    "profit_factor": bt_sum.get("profit_factor"),
                    "warning_signals": bt_sum.get("warning_signals", 0),
                    "warnings_accurate": bt_sum.get("warnings_accurate", 0),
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
                "group_id": gid,
                "group_name": gname,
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
        "groups": groups,
        "watchlist": tickers,
        "backtest_aggregates": backtest_aggregates,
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
    parser.add_argument(
        "--max-fetches",
        type=int,
        default=None,
        help="Optional cap on live network requests before reusing prior cached files.",
    )
    args = parser.parse_args()

    try:
        doc = run_pipeline(
            watchlist_path=args.watchlist,
            output_dir=args.output_dir,
            years=args.years,
            demo=args.demo,
            force_refresh=args.force_refresh,
            max_fetches=args.max_fetches,
        )
    except CacheWarmupPending as exc:
        # actions/cache persists partial progress only when the job succeeds.
        if not args.max_fetches or os.environ.get("GITHUB_ACTIONS") != "true":
            raise
        print(f"::warning::{exc} Dashboard unchanged. Resume on the next sync.")
        return
    print(
        f"PulseWave pipeline complete ({doc['data_source']}): "
        f"{len(doc['tickers'])} tickers across {len(doc['groups'])} groups written to {args.output_dir}"
    )


if __name__ == "__main__":
    main()
