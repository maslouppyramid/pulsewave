"""Prepare local IV-01 snapshots. Inputs and dated estimates stay outside Git."""

import exchange_calendars as xc
import numpy as np
import pandas as pd

from . import direction_study as shared

CACHE = shared.CACHE / "iv"
PLAN = shared.REGISTRY / "IV-01-v1.plan.json"
RESULT = shared.REGISTRY / "IV-01-v1.result.json"
URLS = {s: f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{s}_History.csv" for s in ("VIX", "SPX")}


def sessions():
    return xc.get_calendar("XNYS", start="2004-01-01", end="2026-11-30").sessions


def align(values, dates, allowed_extra):
    if not values.index.is_unique or not values.index.is_monotonic_increasing:
        raise ValueError("Duplicate or unordered dates")
    if len(values.index.difference(dates)) != allowed_extra:
        raise ValueError("Unexpected non-session observations")
    clean = values.reindex(dates)
    if not np.isfinite(clean).all() or not (clean > 0).all():
        raise ValueError("Missing or invalid prices")
    return clean


def load():
    dates = sessions()
    frame = pd.DataFrame(index=dates)
    for code, key, n in [("VIX", "CLOSE", 35), ("SPX", "SPX", 0)]:
        path = CACHE / (code + ".csv")
        series = pd.read_csv(path, index_col="DATE", parse_dates=["DATE"], date_format="%m/%d/%Y")[key]
        frame[code] = align(series.loc["2004-01-01":"2026-11-30"], dates, n)
    frame.index.name = "session"
    return frame


def identity(frame):
    return shared.sha(frame.to_csv(date_format="%Y-%m-%d", float_format="%.6f").encode())
