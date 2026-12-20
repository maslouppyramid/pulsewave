"""Production Package adapters. Research challengers never enter this registry implicitly."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pandas as pd

from backend.packages.pkg1_elliott_wave import analyze_elliott_wave
from backend.packages.pkg6_relative_strength import analyze_relative_strength


@dataclass(frozen=True)
class Context:
    bars: pd.DataFrame
    timeframe: str
    averages: dict
    weekly: pd.DataFrame
    benchmark: dict[str, pd.DataFrame]


@dataclass(frozen=True)
class Package:
    name: str
    version: str
    run: Callable[[Context], Any]
    summary_fields: tuple[str, ...] = ()
    timeframes: tuple[str, ...] = ("daily", "weekly")


def elliott(ctx: Context):
    return analyze_elliott_wave(
        df=ctx.bars,
        timeframe=ctx.timeframe,
        ma_hierarchy=ctx.averages,
        weekly_df=ctx.weekly if ctx.timeframe == "daily" else None,
        spy_df=ctx.benchmark["daily"],
    )


def relative(ctx: Context):
    return analyze_relative_strength(
        df=ctx.bars,
        timeframe=ctx.timeframe,
        spy_df=ctx.benchmark[ctx.timeframe],
    )


PACKAGES = {
    "pkg1_elliott_wave": Package("Elliott Wave", "v1.2", elliott, ("a_plus_setup",)),
    "pkg6_relative_strength": Package("Relative Strength", "unversioned", relative, ("rs_rank",)),
}


def summarize(packages: dict) -> dict:
    result = {}
    for key, payload in packages.items():
        fields = {"status": payload["status"], "badge": payload["badge"]}
        for field in PACKAGES[key].summary_fields:
            fields[field] = payload.get(field, payload.get("metrics", {}).get(field))
        result[key] = fields
    return result
