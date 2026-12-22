"""RS-02. Fixed-cohort, delayed monthly rotation. See docs/RS-02_SPEC.md."""

import json
from pathlib import Path

import exchange_calendars as xc
import numpy as np
import pandas as pd

from .relative_strength_study import CACHE, REG, ROOT, digest

DIR = CACHE / "rs02"
PLAN = REG / "RS-02.plan.json"
RESULT = REG / "RS-02.result.json"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def load():
    plan = json.loads(PLAN.read_bytes())
    tickers = sorted(plan["universe"])
    locked = json.loads((ROOT / "backend/research/benchmark_universe.json").read_bytes())["splits"]["holdout"]
    require(len(tickers) == 18 and not set(locked).intersection(tickers), "Panel mismatch")
    require(digest(ROOT / plan["spec"]) == plan["spec_sha256"], "Protocol changed")
    for f, meta in plan["inputs"].items():
        require(digest(DIR / f) == meta["sha256"], "Restore private source " + f)
    calendar = xc.get_calendar("XNYS", start=plan["first"], end=plan["cutoff"]).sessions
    close = {}
    volume = {}
    dollar = {}
    coverage = {}
    for s in tickers:
        raw = json.loads((DIR / (s + ".json")).read_bytes())["chart"]["result"][0]
        require(raw["meta"]["symbol"] == s and raw["meta"]["currency"] == "USD", s)
        dates = (
            pd.to_datetime(raw["timestamp"], unit="s", utc=True)
            .tz_convert("America/New_York")
            .tz_localize(None)
            .normalize()
        )
        require(dates.is_unique and dates.is_monotonic_increasing and dates[0] < calendar[0], s + " history")
        require(dates[dates >= calendar[0]].equals(calendar), s + " calendar")
        q = raw["indicators"]["quote"][0]
        a = pd.Series(raw["indicators"]["adjclose"][0]["adjclose"], index=dates, dtype=float)
        c = pd.Series(q["close"], index=dates, dtype=float)
        vol = pd.Series(q["volume"], index=dates, dtype=float)
        div = pd.Series(0.0, index=dates)
        for event in raw.get("events", {}).get("dividends", {}).values():
            d = (
                pd.Timestamp(event["date"], unit="s", tz="UTC")
                .tz_convert("America/New_York")
                .tz_localize(None)
                .normalize()
            )
            if d >= calendar[0]:
                require(d in div.index, s + " distribution date")
                div.loc[d] += event["amount"]
        expected = c.shift() / (c.shift() - div)
        discrepancy = ((a / c) / (a / c).shift() - expected).reindex(calendar)
        require(discrepancy.abs().le(0.0001).all(), s + " corporate action")
        close[s] = a.reindex(calendar)
        volume[s] = vol.reindex(calendar)
        dollar[s] = (vol * c).reindex(calendar)
        coverage[s] = {
            "first": str(dates[0].date()),
            "zero_volume": int(volume[s].eq(0).sum()),
            "max_adjustment_error_bp": float(discrepancy.abs().max() * 10000),
        }
    p, v, dv = map(pd.DataFrame, (close, volume, dollar))
    require(
        np.isfinite([p.values, v.values, dv.values]).all()
        and (p > 0).all().all()
        and (v >= 0).all().all()
        and (dv >= 0).all().all(),
        "Invalid observation",
    )
    return p, v, dv, coverage


def schedule(p, v, dv):
    """Return one row per completed signal. Leave the final forward return unknown."""
    first = np.flatnonzero(~p.index.to_period("M").duplicated())
    loc = np.arange(13, len(first))
    end = first[loc] - 1
    entry = first[loc]
    prior = first[loc - 1] - 1
    base = first[loc - 12] - 1
    require((v.iloc[entry] > 0).all().all(), "Zero volume at execution")
    dates = p.index[end]
    ranks = pd.DataFrame(p.values[prior] / p.values[base] - 1, index=dates, columns=p.columns)
    # A stale price known at formation makes the fund ineligible in both portfolios.
    ranks = ranks.where((v.values[prior] > 0) & (v.values[base] > 0))
    liquidity = dv.rolling(63).median().iloc[end]
    prices = p.iloc[entry].set_axis(dates)
    return ranks, liquidity, prices.shift(-1) / prices - 1, p.index[entry]


def allocate(scores, eligible):
    require(eligible.sum(axis=1).min() >= 8 and scores.where(eligible, 0).notna().all().all(), "Too few funds")
    require(scores.columns.tolist() == sorted(scores.columns), "Tie order")
    ranks = scores.where(eligible).rank(axis=1, ascending=False, method="first")
    return (ranks <= 4).astype(float) / 4, eligible.div(eligible.sum(axis=1), axis=0), ranks


def portfolio(weights, returns, bp):
    """Solve f = 1 - cost * sum(abs(f * target - drift)). Liquidate at last close."""
    require(weights.index.equals(returns.index) and weights.columns.equals(returns.columns), "Alignment")
    w = weights.values.astype(float)
    y = returns.values
    require(
        np.isfinite(y).all() and (y > -1).all() and (w >= 0).all() and np.allclose(w.sum(axis=1), 1),
        "Invalid portfolio",
    )
    gross = (w * y).sum(axis=1)
    drift = np.vstack([np.zeros(w.shape[1]), (w * (1 + y) / (1 + gross[:, None]))[:-1]])
    c = bp / 10000.0
    f = np.ones(len(w))
    for _ in range(10):
        f = 1 - c * np.abs(f[:, None] * w - drift).sum(axis=1)
    trade = np.abs(f[:, None] * w - drift).sum(axis=1)
    require(np.allclose(1 - f, c * trade, atol=1e-13, rtol=0), "Cost convergence")
    factor = f * (1 + gross)
    trade[-1] += factor[-1]
    factor[-1] *= 1 - c
    wealth = np.r_[1.0, factor.cumprod()]
    stats = {
        "growth": float(wealth[-1] ** (12 / len(y)) - 1),
        "drawdown": float((wealth / np.maximum.accumulate(wealth) - 1).min()),
        "volatility": float(factor.std(ddof=1) * np.sqrt(12)),
        "traded": float(trade.mean()),
        "positive": float((factor > 1).mean()),
    }
    return pd.Series(factor - 1, index=returns.index), stats


def interval(diff):
    n = len(diff)
    start = np.random.default_rng(602).integers(n, size=(10000, (n + 5) // 6))
    idx = ((start[:, :, None] + np.arange(6)) % n).reshape(10000, -1)[:, :n]
    return np.quantile(np.asarray(diff)[idx].mean(axis=1), [0.025, 0.975]).tolist()


def compare(w, ref, y, cost=10):
    a, leaders = portfolio(w, y, cost)
    b, base = portfolio(ref, y, cost)
    diff = 10000 * (a - b)
    return (
        {
            "gap_bp": float(diff.mean()),
            "beats": float((diff > 0).mean()),
            "wins_in_loss": float(((a < 0) & (a > b)).mean()),
            "leaders": leaders,
            "benchmark": base,
        },
        a,
        b,
        diff,
    )


def decide(primary, ci, periods, stress):
    if len(periods) != 4 or sum(g["n"] for g in periods) < 120 or min(g["n"] for g in periods) < 20:
        return "INCONCLUSIVE"
    if ci[1] < 10:
        return "REJECTED_FOR_MINIMUM"
    if (
        primary["gap_bp"] >= 10
        and ci[0] > 0
        and sum(g["gap_bp"] > 0 for g in periods) >= 3
        and stress["gap_bp"] > 0
        and primary["leaders"]["drawdown"] >= primary["benchmark"]["drawdown"] - 0.05
    ):
        return "PROMISING"
    return "INCONCLUSIVE"


def transitions(w, ranks, y):
    active = w > 0
    old = active.shift(fill_value=False)
    entered = active & ~old
    left = old & ~active
    changed = left.any(axis=1)
    gap = (y.where(entered).mean(axis=1) - y.where(left).mean(axis=1))[changed]
    best = y.where(ranks == 1).sum(axis=1)
    return {
        "changed": int(changed.sum()),
        "comparisons": len(w) - 1,
        "retained": float((active & old).sum().sum() / ((len(w) - 1) * 4)),
        "entry_gap_bp": float(10000 * gap.mean()) if len(gap) else None,
        "entry_beats": float((gap > 0).mean()) if len(gap) else None,
        "top_one_beats": float((best > y.where(ranks.notna()).mean(axis=1)).mean()),
    }


def evaluate(p, v, dv):
    scores, liq, returns, execution = schedule(p, v, dv)
    allw, basket, ranks = allocate(scores, scores.notna())
    w, b, y = allw.iloc[:-1], basket.iloc[:-1], returns.iloc[:-1]
    require(returns.iloc[-1].isna().all() and y.notna().all().all(), "Incomplete sample")
    stats, a, base, gap = compare(w, b, y)
    ci = interval(gap)
    periods = []
    for _, g in gap.groupby(np.searchsorted([2019, 2022, 2025], gap.index.year, side="right")):
        periods.append(
            {
                "start": str(g.index[0].date()),
                "end": str(g.index[-1].date()),
                "n": len(g),
                "gap_bp": float(g.mean()),
                "beats": float((g > 0).mean()),
            }
        )
    stress = compare(w, b, y, 25)[0]
    trimmed = gap.drop(gap.nlargest(5).index)
    thin = (liq >= 1000000) & scores.notna()
    lw, lb, _ = allocate(scores, thin)
    liquid = compare(lw.iloc[:-1], lb.iloc[:-1], y)[0]
    liquid["min_funds"] = int(thin.iloc[:-1].sum(axis=1).min())
    liquid["screened_months"] = int((~thin.iloc[:-1]).any(axis=1).sum())
    exclusions = {}
    for symbol in scores:
        alt = scores.drop(columns=symbol)
        aw, ab, _ = allocate(alt, alt.notna())
        exclusions[symbol] = compare(aw.iloc[:-1], ab.iloc[:-1], y.drop(columns=symbol))[0]["gap_bp"]
    worst = gap.idxmin()
    last = ranks.iloc[-1].sort_values()
    report = {
        "excluded": {str(t.date()): list(row.index[row.isna()]) for t, row in scores.iterrows() if row.isna().any()},
        "verdict": decide(stats, ci, periods, stress),
        "n": len(w),
        "first_signal": str(w.index[0].date()),
        "last_signal": str(w.index[-1].date()),
        "first_fill": str(execution[0].date()),
        "end": str(execution[-1].date()),
        "primary": stats,
        "ci_bp": ci,
        "periods": periods,
        "zero_cost": compare(w, b, y, 0)[0],
        "stress": stress,
        "liquid": liquid,
        "omit_one_bp": exclusions,
        "remove_best_five": {"gap_bp": float(trimmed.mean()), "ci_bp": interval(trimmed)},
        "worst": {"signal": str(worst.date()), "gap_bp": float(gap[worst])},
        "transitions": transitions(w, ranks.iloc[:-1], y),
        "unscored": {
            "signal": str(scores.index[-1].date()),
            "order": list(last.index),
            "previous": list(ranks.iloc[-2].sort_values().index),
            "liquid_leaders": list(lw.columns[lw.iloc[-1] > 0]),
        },
    }
    audit = pd.DataFrame(
        {
            "entry": execution[:-1],
            "exit": execution[1:],
            "leader_net": a,
            "reference_net": base,
            "gap_bp": gap,
            "held": [",".join(row.index[row > 0]) for _, row in w.iterrows()],
        },
        index=w.index,
    )
    return report, audit


def main():
    p, v, dv, checks = load()
    scores, audit = evaluate(p, v, dv)
    text = audit.to_csv(index_label="signal", float_format="%.12g")
    import hashlib

    data = {
        "study": "RS-02",
        "parent": "RS-01",
        "engine_sha256": digest(Path(__file__)),
        "plan_sha256": digest(PLAN),
        "evaluated_holdout": False,
        "audit_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "coverage": checks,
        "scores": scores,
    }
    saved = json.dumps(data, allow_nan=False, indent=2) + "\n"
    if RESULT.exists():
        require(RESULT.read_text() == saved, "Different result. Preserve the study and register a new ID.")
        print("Exact RS-02 replay")
    else:
        with RESULT.open("x") as f:
            f.write(saved)
    (DIR / "RS-02-audit.csv").write_text(text)
    print(scores["verdict"], scores["primary"]["gap_bp"], scores["ci_bp"])


if __name__ == "__main__":
    main()
