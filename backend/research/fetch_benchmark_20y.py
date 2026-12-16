"""Resumable batch fetcher for the 180-ticker unseen 20-year benchmark universe.

Strictly enforces Tiingo's free-tier hourly quota (--batch-size 45 max HTTP requests
per invocation, including failed/404 requests), validates zero overlap with
watchlist.json, interleaves across all 10 market buckets, and stops immediately
without marking tickers failed if HTTP 429 is returned.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.fetch_tiingo import TIINGO_BASE_URL, load_watchlist

MANIFEST_PATH = Path(__file__).resolve().parent / "benchmark_universe.json"
CACHE_DIR = ROOT_DIR / "backend" / ".cache" / "benchmark20y"
STATUS_PATH = CACHE_DIR / "_fetch_status.json"


def _is_valid_cached_json(path: Path) -> bool:
    if not path.exists() or path.stat().st_size < 16:
        return False
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
        return isinstance(rows, list) and len(rows) > 0
    except (OSError, ValueError):
        return False


def _build_round_robin_primary(manifest: dict[str, Any]) -> list[tuple[str, str]]:
    """Interleave tickers round-robin across all 10 buckets so every batch is balanced."""
    buckets = manifest["buckets"]
    max_len = max(len(b["tickers"]) for b in buckets)
    ordered: list[tuple[str, str]] = []
    for idx in range(max_len):
        for b in buckets:
            syms = b["tickers"]
            if idx < len(syms):
                ordered.append((str(syms[idx]).strip().upper(), str(b["name"])))
    return ordered


def _validate_manifest(manifest: dict[str, Any], watchlist_path: Path) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    watchlist_syms = set(load_watchlist(watchlist_path))
    primaries = _build_round_robin_primary(manifest)
    backups = [(str(x["ticker"]).strip().upper(), str(x["bucket"])) for x in manifest.get("backup_tickers", [])]

    all_primary_syms = [sym for sym, _ in primaries]
    all_backup_syms = [sym for sym, _ in backups]
    combined = all_primary_syms + all_backup_syms

    if len(set(combined)) != len(combined):
        dups = sorted({s for s in combined if combined.count(s) > 1})
        raise ValueError(f"Duplicate tickers detected in benchmark_universe.json: {dups}")

    overlap = sorted(set(combined) & watchlist_syms)
    if overlap:
        raise ValueError(f"Manifest overlaps with watchlist.json (violates unseen constraint): {overlap}")

    return primaries, backups


def _load_status() -> dict[str, Any]:
    if STATUS_PATH.exists():
        try:
            data = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except (OSError, ValueError):
            pass
    return {"failed": {}, "history": []}


def _save_status(status: dict[str, Any]) -> None:
    tmp = STATUS_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(status, indent=2), encoding="utf-8")
    tmp.replace(STATUS_PATH)


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch unseen 20Y benchmark OHLCV in rate-safe Tiingo batches.")
    parser.add_argument("--batch-size", type=int, default=45, help="Maximum total HTTP requests to make this run (default: 45).")
    parser.add_argument("--delay", type=float, default=0.35, help="Delay in seconds between HTTP requests (default: 0.35).")
    parser.add_argument("--skip-first", type=int, default=0, help="Skip the first N primary round-robin tickers (default: 0).")
    parser.add_argument(
        "--min-interval-minutes",
        type=float,
        default=0.0,
        help="Minimum minutes elapsed since last_run_utc before fetching; sleeps if needed (default: 0).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print queue, skipped tickers, and sample targets without making any HTTP calls.",
    )
    args = parser.parse_args()

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    target_count = int(manifest.get("target_count", 180))
    start_date = str(manifest.get("start_date", "2006-01-01"))

    primaries, backups = _validate_manifest(manifest, ROOT_DIR / "watchlist.json")
    skipped_primaries = primaries[: args.skip_first] if args.skip_first > 0 else []
    active_primaries = primaries[args.skip_first :] if args.skip_first > 0 else primaries
    effective_target = max(0, target_count - args.skip_first)

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    status = _load_status()
    failed_map: dict[str, str] = dict(status.get("failed", {}))

    def count_cached_ok() -> int:
        all_candidates = [sym for sym, _ in active_primaries] + [sym for sym, _ in backups]
        return sum(1 for sym in all_candidates if _is_valid_cached_json(CACHE_DIR / f"{sym}.json"))

    # Queue remaining active primaries first, then backups only when needed to fill effective_target
    pending_primaries = [
        (sym, bname)
        for sym, bname in active_primaries
        if sym not in failed_map and not _is_valid_cached_json(CACHE_DIR / f"{sym}.json")
    ]
    pending_backups = [
        (sym, bname)
        for sym, bname in backups
        if sym not in failed_map and not _is_valid_cached_json(CACHE_DIR / f"{sym}.json")
    ]

    cached_ok = count_cached_ok()
    print(
        f"Benchmark Universe Check: target={effective_target} (skip_first={args.skip_first}), "
        f"already_cached={cached_ok}, failed_404={len(failed_map)}, pending_primary={len(pending_primaries)}"
    )

    if args.dry_run:
        print(f"Skipped primaries ({len(skipped_primaries)}): first5={[s for s, _ in skipped_primaries[:5]]}, last5={[s for s, _ in skipped_primaries[-5:]]}")
        print(f"Queued primaries  ({len(pending_primaries)}): first5={[s for s, _ in pending_primaries[:5]]}, last5={[s for s, _ in pending_primaries[-5:]]}")
        print(f"Backup pool       ({len(pending_backups)}): {[s for s, _ in pending_backups]}")
        return

    load_dotenv(ROOT_DIR / ".env")
    token = (
        os.environ.get("TIINGO_API_KEY_RAW", "")
        or os.environ.get("TIINGO_API_KEY", "")
    ).strip()
    if not token:
        print("ERROR: TIINGO_API_KEY is not set in environment or .env.", file=sys.stderr)
        sys.exit(2)

    headers = {
        "Authorization": f"Token {token}",
        "Content-Type": "application/json",
    }

    if cached_ok >= effective_target:
        print(f"Target {effective_target} unseen tickers already cached. Nothing to fetch.")
        status.update({
            "target": effective_target,
            "skip_first": args.skip_first,
            "cached_ok": cached_ok,
            "remaining": 0,
            "last_fetched_count": 0,
            "failed": failed_map,
            "last_run_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        })
        _save_status(status)
        return

    if args.min_interval_minutes > 0 and status.get("last_run_utc"):
        try:
            last_dt = datetime.fromisoformat(str(status["last_run_utc"]))
            elapsed_sec = (datetime.now(UTC) - last_dt).total_seconds()
            needed_sec = args.min_interval_minutes * 60.0
            if 0.0 <= elapsed_sec < needed_sec:
                wait_sec = min(1500.0, needed_sec - elapsed_sec)
                print(
                    f"Cooldown active ({elapsed_sec / 60.0:.1f}m elapsed < {args.min_interval_minutes:.1f}m): "
                    f"sleeping {wait_sec:.0f}s before fetching..."
                )
                time.sleep(wait_sec)
        except ValueError:
            pass

    http_requests = 0
    fetched_this_run: list[str] = []
    rate_limited = False

    queue = list(pending_primaries)
    backup_cursor = 0

    idx = 0
    while idx < len(queue) and http_requests < args.batch_size and cached_ok < effective_target:
        sym, bucket = queue[idx]
        idx += 1

        if sym in failed_map or _is_valid_cached_json(CACHE_DIR / f"{sym}.json"):
            continue

        if http_requests > 0 and args.delay > 0:
            time.sleep(args.delay)

        url = TIINGO_BASE_URL.format(ticker=sym)
        http_requests += 1
        try:
            resp = requests.get(
                url,
                headers=headers,
                params={"startDate": start_date, "format": "json"},
                timeout=30,
            )
        except requests.RequestException as exc:
            print(f"  [ERR {http_requests:2d}/{args.batch_size}] {sym:6s} ({bucket}): network error: {exc}", file=sys.stderr)
            continue

        if resp.status_code in (401, 403):
            print(f"ERROR: Tiingo rejected API key (HTTP {resp.status_code}) on {sym}. Aborting.", file=sys.stderr)
            sys.exit(3)

        if resp.status_code == 429:
            print(f"  [429] Hit Tiingo hourly rate limit on {sym} after {http_requests} HTTP calls. Stopping cleanly for retry in next batch.")
            rate_limited = True
            break

        if resp.status_code == 404:
            print(f"  [404] {sym:6s} ({bucket}): not found on Tiingo -> recording permanent failure & queuing backup.")
            failed_map[sym] = "HTTP 404"
            if backup_cursor < len(pending_backups):
                queue.append(pending_backups[backup_cursor])
                backup_cursor += 1
            continue

        if resp.status_code != 200:
            print(f"  [HTTP {resp.status_code}] {sym:6s} ({bucket}): unexpected status -> skipping for retry.")
            continue

        try:
            rows = resp.json()
        except ValueError:
            print(f"  [BAD_JSON] {sym:6s} ({bucket}): invalid JSON response.")
            continue

        if not isinstance(rows, list) or len(rows) == 0:
            print(f"  [EMPTY] {sym:6s} ({bucket}): zero rows returned -> recording failure & queuing backup.")
            failed_map[sym] = "Empty dataset"
            if backup_cursor < len(pending_backups):
                queue.append(pending_backups[backup_cursor])
                backup_cursor += 1
            continue

        out_path = CACHE_DIR / f"{sym}.json"
        tmp_path = CACHE_DIR / f"{sym}.json.tmp"
        tmp_path.write_text(json.dumps(rows), encoding="utf-8")
        tmp_path.replace(out_path)

        cached_ok += 1
        fetched_this_run.append(sym)
        first_dt = str(rows[0].get("date", ""))[:10]
        last_dt = str(rows[-1].get("date", ""))[:10]
        print(f"  [{http_requests:2d}/{args.batch_size}] {sym:6s} ({bucket:36s}): {len(rows):4d} rows ({first_dt}..{last_dt})")

        # If we ran through primaries and still short of target due to earlier failures, append next backup
        if idx >= len(queue) and cached_ok < effective_target and backup_cursor < len(pending_backups):
            queue.append(pending_backups[backup_cursor])
            backup_cursor += 1

    remaining = max(0, effective_target - cached_ok)
    now_utc = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    history = list(status.get("history", []))
    history.append({
        "run_utc": now_utc,
        "http_requests": http_requests,
        "fetched_count": len(fetched_this_run),
        "rate_limited": rate_limited,
        "cached_ok": cached_ok,
        "tickers": fetched_this_run,
    })
    status.update({
        "target": effective_target,
        "skip_first": args.skip_first,
        "cached_ok": cached_ok,
        "remaining": remaining,
        "last_fetched_count": len(fetched_this_run),
        "failed": failed_map,
        "last_run_utc": now_utc,
        "history": history,
    })
    _save_status(status)

    print(
        f"\nBatch complete: fetched={len(fetched_this_run)}, http_requests={http_requests}/{args.batch_size}, "
        f"cached_ok={cached_ok}/{effective_target}, remaining={remaining}, permanent_failed={len(failed_map)}"
    )
    if rate_limited and len(fetched_this_run) < 35:
        sys.exit(4)


if __name__ == "__main__":
    main()
