"""Tiingo End-of-Day (EOD) OHLCV market data fetcher with caching and demo data support."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from collections.abc import Iterable
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from dotenv import load_dotenv

TIINGO_BASE_URL = "https://api.tiingo.com/tiingo/daily/{ticker}/prices"
BENCHMARK_TICKER = "SPY"


class TiingoError(RuntimeError):
    """Base error raised for Tiingo API failures."""


class CacheWarmupPending(TiingoError):
    """A later sync must finish filling the watchlist cache before publishing."""


class TiingoRateLimit(TiingoError):
    """Stop a budgeted run immediately when the provider throttles requests."""


class TiingoAuthError(TiingoError):
    """Raised when Tiingo rejects TIINGO_API_KEY (401/403)."""


def load_watchlist_groups(watchlist_path: Path) -> list[dict[str, object]]:
    """Load categorized watchlist groups from watchlist.json (also supports legacy flat lists)."""
    raw = json.loads(watchlist_path.read_text(encoding="utf-8"))

    if isinstance(raw, list):
        raw_groups = [{"id": "default", "name": "Watchlist", "tickers": raw}]
    elif isinstance(raw, dict) and isinstance(raw.get("groups"), list):
        raw_groups = raw["groups"]
    else:
        raise TypeError(f"Expected JSON array or {{'groups': [...]}} object in {watchlist_path}")

    groups: list[dict[str, object]] = []
    seen_ids: set[str] = set()
    for idx, entry in enumerate(raw_groups):
        if not isinstance(entry, dict) or not isinstance(entry.get("tickers"), list):
            raise TypeError(f"Invalid group entry at index {idx} in {watchlist_path}")
        name = str(entry.get("name") or f"Group {idx + 1}").strip()
        raw_id = str(entry.get("id") or name.lower().replace(" ", "-")).strip()
        gid = "".join(ch if ch.isalnum() or ch == "-" else "-" for ch in raw_id.lower()).strip("-") or f"group-{idx + 1}"
        if gid in seen_ids:
            gid = f"{gid}-{idx + 1}"
        seen_ids.add(gid)

        seen_syms: set[str] = set()
        syms: list[str] = []
        for item in entry["tickers"]:
            sym = str(item).strip().upper()
            if sym and sym not in seen_syms:
                seen_syms.add(sym)
                syms.append(sym)
        groups.append({"id": gid, "name": name, "tickers": syms})
    return groups


def load_watchlist(watchlist_path: Path) -> list[str]:
    """Load and deduplicate all uppercase ticker symbols across watchlist groups."""
    groups = load_watchlist_groups(watchlist_path)
    seen: set[str] = set()
    tickers: list[str] = []
    for g in groups:
        for sym in g["tickers"]:  # type: ignore[union-attr]
            if sym not in seen:
                seen.add(sym)
                tickers.append(sym)
    return tickers


def _normalize_tiingo_rows(rows: list[dict]) -> pd.DataFrame:
    """Convert raw Tiingo JSON rows into a clean adjusted Daily OHLCV DataFrame."""
    if not rows:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])

    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"], utc=True).dt.tz_localize(None).dt.normalize()
    df = df.sort_values("date").drop_duplicates(subset=["date"], keep="last").set_index("date")

    def _pick(adj_col: str, raw_col: str) -> pd.Series:
        if adj_col in df.columns and df[adj_col].notna().any():
            return pd.to_numeric(df[adj_col].fillna(df.get(raw_col)), errors="coerce")
        return pd.to_numeric(df[raw_col], errors="coerce")

    out = pd.DataFrame(
        {
            "open": _pick("adjOpen", "open"),
            "high": _pick("adjHigh", "high"),
            "low": _pick("adjLow", "low"),
            "close": _pick("adjClose", "close"),
            "volume": _pick("adjVolume", "volume").fillna(0.0),
        },
        index=df.index,
    ).dropna(subset=["open", "high", "low", "close"])

    # Enforce wick integrity so High >= max(O,C) and Low <= min(O,C)
    out["high"] = np.maximum(out["high"], np.maximum(out["open"], out["close"]))
    out["low"] = np.minimum(out["low"], np.minimum(out["open"], out["close"]))
    out = out[(out["close"] > 0) & (out["low"] > 0)]
    return out


def _latest_cached_file(cache_dir: Path | None, symbol: str) -> Path | None:
    """Return the most recent dated Tiingo cache file for symbol, if any exists."""
    if cache_dir is None or not cache_dir.exists():
        return None
    matches = sorted(cache_dir.glob(f"{symbol}_????-??-??.json"))
    return matches[-1] if matches else None


def fetch_ticker_eod(
    ticker: str,
    api_key: str | None = None,
    years: int = 6,
    cache_dir: Path | None = None,
    force_refresh: bool = False,
    max_retries: int = 3,
    allow_stale_fallback: bool = True,
    stop_on_limit: bool = False,
) -> pd.DataFrame:
    """Fetch adjusted Daily OHLCV history for a single ticker from Tiingo."""
    load_dotenv()
    token = (
        api_key
        or os.environ.get("TIINGO_API_KEY_RAW", "")
        or os.environ.get("TIINGO_API_KEY", "")
    ).strip()
    if not token:
        raise TiingoAuthError("TIINGO_API_KEY environment variable is not set.")

    symbol = ticker.strip().upper()
    start_date = (date.today() - timedelta(days=int(years * 365.25))).isoformat()

    cache_file: Path | None = None
    if cache_dir is not None:
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_file = cache_dir / f"{symbol}_{date.today().isoformat()}.json"
        if cache_file.exists() and not force_refresh:
            cached = json.loads(cache_file.read_text(encoding="utf-8"))
            return _normalize_tiingo_rows(cached)

    url = TIINGO_BASE_URL.format(ticker=symbol)
    headers = {
        "Authorization": f"Token {token}",
        "Content-Type": "application/json",
    }
    params = {"startDate": start_date}

    last_err: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.get(url, headers=headers, params=params, timeout=30)
        except requests.RequestException as exc:
            last_err = exc
            time.sleep(1.5 * attempt)
            continue

        if resp.status_code in (401, 403):
            raise TiingoAuthError(
                f"Tiingo rejected TIINGO_API_KEY for {symbol} (HTTP {resp.status_code}): {resp.text[:200]}"
            )
        if resp.status_code == 404:
            raise TiingoError(f"Ticker {symbol} not found on Tiingo (HTTP 404).")
        if resp.status_code == 429 and stop_on_limit:
            raise TiingoRateLimit(f"Tiingo HTTP 429 for {symbol}")
        if resp.status_code == 429 or resp.status_code >= 500:
            last_err = TiingoError(f"Tiingo transient HTTP {resp.status_code} for {symbol}")
            time.sleep(2.0 * attempt)
            continue
        if resp.status_code != 200:
            raise TiingoError(
                f"Unexpected Tiingo HTTP {resp.status_code} for {symbol}: {resp.text[:200]}"
            )

        rows = resp.json()
        if not isinstance(rows, list):
            raise TiingoError(f"Unexpected Tiingo response shape for {symbol}: {type(rows)}")
        frame = _normalize_tiingo_rows(rows)
        if frame.empty:
            raise TiingoError(f"No usable Tiingo prices for {symbol}")
        if cache_file is not None:
            cache_file.write_text(json.dumps(rows), encoding="utf-8")
        return frame

    if allow_stale_fallback:
        stale = _latest_cached_file(cache_dir, symbol)
        if stale is not None:
            print(
                f"[tiingo] Warning: {last_err}; falling back to prior cache {stale.name}",
                file=sys.stderr,
            )
            return _normalize_tiingo_rows(json.loads(stale.read_text(encoding="utf-8")))

    raise TiingoError(f"Failed fetching {symbol} from Tiingo after {max_retries} attempts: {last_err}")


def fetch_universe_eod(
    tickers: Iterable[str],
    api_key: str | None = None,
    years: int = 6,
    cache_dir: Path | None = None,
    force_refresh: bool = False,
    pause_seconds: float = 0.25,
    max_fetches: int | None = None,
    target_session: str | None = None,
) -> dict[str, pd.DataFrame]:
    """Fetch Daily OHLCV for every ticker plus SPY benchmark."""
    universe = list(dict.fromkeys([t.strip().upper() for t in tickers] + [BENCHMARK_TICKER]))
    results: dict[str, pd.DataFrame] = {}
    if max_fetches is not None and max_fetches < 0:
        raise ValueError("max_fetches must be non-negative")
    latest = {symbol: _latest_cached_file(cache_dir, symbol) for symbol in universe}
    today = date.today().isoformat()
    # Missing first, then oldest. A second wave may start after midnight UTC.
    order = sorted(universe, key=lambda sym: latest[sym].stem[-10:] if latest[sym] else "")
    attempts = 0
    missing = []
    for symbol in order:
        cached = latest[symbol]
        current = cached and cached.stem.endswith(today) and not force_refresh
        # A download date is not proof of coverage. Reuse across midnight if the
        # session matches, and retry stale same-day downloads in the next wave.
        if cached and target_session and not force_refresh:
            frame = _normalize_tiingo_rows(json.loads(cached.read_text(encoding="utf-8")))
            if not frame.empty and frame.index[-1].date().isoformat() == target_session:
                results[symbol] = frame
                continue
            current = False
        if current or (max_fetches is not None and attempts >= max_fetches):
            if cached is None:
                missing.append(symbol)
                continue
            if not current:
                print(f"[tiingo] Budget reached, using {cached.name}", file=sys.stderr)
            results[symbol] = _normalize_tiingo_rows(json.loads(cached.read_text(encoding="utf-8")))
            continue

        # A capped run spends at most one HTTP attempt per symbol, including failures.
        if attempts and pause_seconds > 0:
            time.sleep(pause_seconds)
        attempts += 1
        try:
            results[symbol] = fetch_ticker_eod(
                symbol, api_key=api_key, years=years, cache_dir=cache_dir,
                force_refresh=force_refresh or target_session is not None,
                max_retries=1 if max_fetches is not None else 3, stop_on_limit=max_fetches is not None,
            )
        except TiingoRateLimit as exc:
            if cache_dir is None or attempts == 1:
                raise
            raise CacheWarmupPending(f"{exc}. Stopped after {attempts} attempts, preserving cache.") from exc

    if missing:
        raise CacheWarmupPending(
            f"Budget reached after {attempts} requests. Cached {len(results)}/{len(universe)}. "
            f"Still missing: {', '.join(missing)}"
        )
    results = {symbol: results[symbol] for symbol in universe}
    return results


# ---------------------------------------------------------------------------
# Deterministic synthetic EOD generator (--demo mode ONLY)
# ---------------------------------------------------------------------------

def _build_piecewise_path(
    n: int,
    waypoints: list[tuple[float, float]],
    noise_scale: float,
    rng: np.random.Generator,
) -> np.ndarray:
    """Interpolate log-price waypoints across n trading days with realistic noise."""
    xs = np.array([w[0] * (n - 1) for w in waypoints], dtype=float)
    ys = np.log(np.array([w[1] for w in waypoints], dtype=float))
    t = np.arange(n, dtype=float)
    base_log = np.interp(t, xs, ys)
    # Smooth AR(1) noise that fades toward the final 15 bars so structural endings stay clean
    eps = rng.normal(0.0, noise_scale, size=n)
    ar = np.zeros(n, dtype=float)
    for i in range(1, n):
        ar[i] = 0.72 * ar[i - 1] + eps[i]
    fade = np.ones(n)
    fade[-18:] = np.linspace(0.65, 0.08, 18)
    return np.exp(base_log + ar * fade)


def generate_demo_eod(ticker: str, years: int = 6) -> pd.DataFrame:
    """Generate deterministic multi-year synthetic Daily OHLCV data for offline UI/test verification.

    Each default watchlist ticker models a distinct Elliott Wave / Relative Strength regime
    so every automated rule, scorecard, and UI state can be exercised deterministically.
    """
    symbol = ticker.strip().upper()
    seed = int(hashlib.sha256(f"pulsewave-demo-{symbol}".encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(seed)

    end_day = pd.Timestamp(date.today())
    # Align end_day to last weekday
    while end_day.weekday() >= 5:
        end_day -= pd.Timedelta(days=1)
    dates = pd.bdate_range(end=end_day, periods=int(years * 252))
    n = len(dates)

    # Waypoints: (fraction of series 0..1, price)
    profiles: dict[str, tuple[list[tuple[float, float]], float, str]] = {
        "SPY": (
            [(0.0, 320), (0.22, 465), (0.38, 365), (0.62, 515), (0.82, 585), (1.0, 625)],
            0.008,
            "benchmark",
        ),
        # Classic A+ Wave 2 pullback into 0.618-0.786 Fib + 200 DMA with bullish divergence & bounce
        "OSS": (
            [
                (0.0, 2.2), (0.25, 3.6), (0.50, 2.1), (0.68, 2.6),
                (0.76, 2.05),  # W1 start
                (0.88, 5.40),  # W1 high
                (0.925, 3.60), # Wave A low
                (0.955, 4.35), # Wave B bounce
                (0.985, 2.86), # Wave C / W2 sweet spot low (log ~67% retrace, near 200 DMA)
                (0.992, 2.94),
                (1.000, 3.38), # Strong bounce & 9/21 EMA reclaim
            ],
            0.014,
            "w2_aplus",
        ),
        # Strong Wave 3 impulse leader outperforming SPY
        "ALAB": (
            [
                (0.0, 36), (0.30, 52), (0.58, 41),
                (0.68, 38.0),  # W1 start
                (0.80, 74.0),  # W1 high
                (0.87, 51.0),  # W2 low
                (0.95, 118.0), # W3 surge
                (1.00, 146.0), # Active W3 breakout
            ],
            0.016,
            "w3_leader",
        ),
        # Shallow Wave 4 flat pullback above Wave 1 high
        "RDW": (
            [
                (0.0, 3.8), (0.35, 3.1), (0.55, 3.6),
                (0.62, 3.00),  # W1 start
                (0.73, 7.20),  # W1 high
                (0.79, 4.55),  # W2 low
                (0.92, 16.40), # W3 high
                (0.96, 11.40), # W4 A
                (0.982, 13.80),# W4 B
                (0.993, 10.60),# W4 C holding well above W1 high (7.20)
                (1.000, 11.85),# Turning up
            ],
            0.015,
            "w4_flat",
        ),
        # Late-stage Wave 5 exhaustion (price higher high, weaker momentum/volume)
        "HYMC": (
            [
                (0.0, 4.8), (0.40, 2.2), (0.58, 2.05),
                (0.62, 1.85),  # W1 start
                (0.72, 3.60),  # W1 high
                (0.77, 2.45),  # W2 low
                (0.87, 6.20),  # W3 high
                (0.92, 4.45),  # W4 low
                (0.992, 8.95), # W5 extended target zone
                (1.000, 8.40), # Heavy-volume rejection candle off high
            ],
            0.014,
            "w5_exhaustion",
        ),
        # Wave B counter-trend trap bounce after Wave A decline
        "LAC": (
            [
                (0.0, 11.0), (0.28, 24.0), (0.55, 7.5), (0.72, 4.2),
                (0.84, 9.80),  # Peak before Wave A
                (0.94, 5.10),  # Wave A low
                (1.00, 7.65),  # Wave B counter-trend bounce (0.618 of A)
            ],
            0.015,
            "wave_b_trap",
        ),
        # Deep A-B-C Wave C pullback approaching 1.0 extension
        "AREC": (
            [
                (0.0, 1.6), (0.30, 3.1), (0.60, 1.15),
                (0.72, 0.95),  # W1 start
                (0.84, 3.40),  # W1 top
                (0.90, 2.15),  # Wave A
                (0.94, 2.82),  # Wave B
                (0.99, 1.52),  # Wave C nearing 0.70 retrace
                (1.00, 1.66),
            ],
            0.016,
            "wave_c",
        ),
        "VELO": (
            [(0.0, 14), (0.35, 6.5), (0.65, 2.8), (0.74, 2.4), (0.85, 6.2), (0.93, 3.85), (1.0, 5.45)],
            0.016,
            "w3_early",
        ),
        "TE": (
            [(0.0, 8.5), (0.30, 11.2), (0.62, 4.8), (0.72, 4.2), (0.84, 9.4), (0.94, 5.95), (1.0, 6.70)],
            0.015,
            "w2_bounce",
        ),
        "ONDS": (
            [(0.0, 4.4), (0.35, 1.9), (0.65, 0.85), (0.72, 0.72), (0.84, 2.65), (0.91, 1.48), (1.0, 3.35)],
            0.017,
            "w3_leader",
        ),
        "LPTH": (
            [(0.0, 2.4), (0.40, 1.5), (0.64, 1.2), (0.73, 1.10), (0.84, 2.95), (0.92, 1.82), (0.985, 3.70), (1.0, 3.55)],
            0.015,
            "w3_mid",
        ),
        "USAR": (
            [(0.0, 9.8), (0.35, 10.4), (0.64, 7.6), (0.72, 6.9), (0.85, 16.8), (0.94, 10.9), (1.0, 13.4)],
            0.016,
            "w3_early",
        ),
        "MOS": (
            [(0.0, 24), (0.28, 66), (0.58, 32), (0.74, 23.5), (0.86, 36.2), (0.94, 27.8), (1.0, 31.4)],
            0.011,
            "w2_recovery",
        ),
    }

    if symbol in profiles:
        waypoints, noise_scale, mode = profiles[symbol]
    else:
        base_p = float(rng.uniform(5.0, 80.0))
        waypoints = [
            (0.0, base_p),
            (0.35, base_p * 1.45),
            (0.65, base_p * 0.92),
            (0.82, base_p * 1.75),
            (0.92, base_p * 1.25),
            (1.0, base_p * 1.58),
        ]
        noise_scale = 0.015
        mode = "generic"

    close = _build_piecewise_path(n, waypoints, noise_scale, rng)
    open_p = np.empty(n, dtype=float)
    open_p[0] = close[0] * (1.0 + rng.normal(0.0, 0.004))
    open_p[1:] = close[:-1] * (1.0 + rng.normal(0.0, 0.004, size=n - 1))

    spread = np.abs(rng.normal(0.014, 0.007, size=n)) + 0.004
    high = np.maximum(open_p, close) * (1.0 + spread)
    low = np.minimum(open_p, close) * np.maximum(0.92, 1.0 - spread)

    base_vol = 60_000_000.0 if symbol == "SPY" else float(rng.uniform(800_000, 6_500_000))
    ret = np.abs(np.diff(close, prepend=close[0]) / np.maximum(close, 1e-6))
    vol = base_vol * (0.7 + 12.0 * ret) * rng.lognormal(0.0, 0.25, size=n)

    # Craft realistic reaction / exhaustion candle & volume signatures at the right edge
    if mode == "w2_aplus":
        # Dry-up volume into low, then bullish hammer + bounce expansion on final bars
        vol[-25:-6] *= 0.55
        low[-6] = close[-6] * 0.935  # Long lower hammer wick at W2 low
        open_p[-6] = close[-6] * 0.992
        vol[-6] = base_vol * 2.4  # Capitulation / absorption spike at low
        for k in range(-5, 0):
            open_p[k] = close[k - 1] * 1.002
            vol[k] = base_vol * 1.85
        # Make final candle a clean bullish engulfing / strong close
        open_p[-1] = close[-2] * 0.995
        low[-1] = min(open_p[-1], close[-1]) * 0.988
        high[-1] = close[-1] * 1.008
    elif mode == "w5_exhaustion":
        # Falling volume on Wave 5 push compared to Wave 3, then heavy-volume upper-wick rejection
        w3_start = int(n * 0.78)
        w3_end = int(n * 0.88)
        vol[w3_start:w3_end] *= 1.85
        vol[-45:-2] *= 0.65
        # Final bar: heavy-volume bearish rejection with long upper wick
        open_p[-1] = close[-2] * 1.01
        high[-1] = close[-2] * 1.075
        close[-1] = open_p[-1] * 0.945
        low[-1] = close[-1] * 0.992
        vol[-1] = base_vol * 2.9

    df = pd.DataFrame(
        {
            "open": np.round(open_p, 4),
            "high": np.round(np.maximum(high, np.maximum(open_p, close)), 4),
            "low": np.round(np.minimum(low, np.minimum(open_p, close)), 4),
            "close": np.round(close, 4),
            "volume": np.round(vol).astype(float),
        },
        index=dates,
    )
    df.index.name = "date"
    return df


def generate_demo_universe(tickers: Iterable[str], years: int = 6) -> dict[str, pd.DataFrame]:
    """Generate deterministic demo Daily OHLCV for all watchlist tickers + SPY."""
    universe = list(dict.fromkeys([t.strip().upper() for t in tickers] + [BENCHMARK_TICKER]))
    return {sym: generate_demo_eod(sym, years=years) for sym in universe}
