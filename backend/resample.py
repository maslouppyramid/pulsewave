"""OHLCV resampling (Daily -> Weekly & Monthly) and core technical indicator helpers."""

from __future__ import annotations

import numpy as np
import pandas as pd


def resample_ohlcv(daily_df: pd.DataFrame, timeframe: str) -> pd.DataFrame:
    """Aggregate Daily OHLCV bars into Daily, Weekly (W-FRI), or Monthly (ME) candles.

    Strictly preserves wick highs and lows (high=max, low=min) for wick-to-wick Elliott Wave analysis.
    """
    if daily_df.empty:
        return daily_df.copy()

    tf = timeframe.strip().lower()
    df = daily_df.sort_index().copy()

    if tf == "daily":
        return df

    rule = "W-FRI" if tf == "weekly" else "ME" if tf == "monthly" else None
    if rule is None:
        raise ValueError(f"Unsupported timeframe: {timeframe!r}")

    agg = (
        df.resample(rule)
        .agg(
            {
                "open": "first",
                "high": "max",
                "low": "min",
                "close": "last",
                "volume": "sum",
            }
        )
        .dropna(subset=["open", "high", "low", "close"])
    )
    agg.index.name = "date"
    return agg


def compute_ema(series: pd.Series, span: int) -> pd.Series:
    """Compute Exponential Moving Average."""
    return series.ewm(span=span, adjust=False, min_periods=min(span, max(1, len(series)))).mean()


def compute_sma(series: pd.Series, window: int) -> pd.Series:
    """Compute Simple Moving Average."""
    return series.rolling(window=window, min_periods=window).mean()


def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Compute Wilder's Relative Strength Index (RSI)."""
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi.fillna(50.0)


def compute_macd(
    series: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Compute MACD line, Signal line, and Histogram."""
    ema_fast = series.ewm(span=fast, adjust=False).mean()
    ema_slow = series.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    hist = macd_line - signal_line
    return macd_line, signal_line, hist


def compute_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Compute Average True Range (Wilder)."""
    prev_close = df["close"].shift(1)
    tr = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - prev_close).abs(),
            (df["low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()


def _latest_valid(series: pd.Series) -> float | None:
    valid = series.dropna()
    if valid.empty:
        return None
    return round(float(valid.iloc[-1]), 4)


def compute_ma_hierarchy(
    daily_df: pd.DataFrame,
    weekly_df: pd.DataFrame,
    monthly_df: pd.DataFrame,
) -> dict[str, float | None]:
    """Compute the 50 & 200 MA hierarchy across Daily, Weekly, and Monthly timeframes."""
    return {
        "ema_9_d": _latest_valid(compute_ema(daily_df["close"], 9)),
        "ema_21_d": _latest_valid(compute_ema(daily_df["close"], 21)),
        "sma_50_d": _latest_valid(compute_sma(daily_df["close"], 50)),
        "sma_200_d": _latest_valid(compute_sma(daily_df["close"], 200)),
        "ema_9_w": _latest_valid(compute_ema(weekly_df["close"], 9)),
        "ema_21_w": _latest_valid(compute_ema(weekly_df["close"], 21)),
        "sma_50_w": _latest_valid(compute_sma(weekly_df["close"], 50)),
        "sma_200_w": _latest_valid(compute_sma(weekly_df["close"], 200)),
        "sma_50_m": _latest_valid(compute_sma(monthly_df["close"], 50)),
        "sma_200_m": _latest_valid(compute_sma(monthly_df["close"], 200)),
    }
