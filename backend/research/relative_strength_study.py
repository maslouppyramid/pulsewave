"""RS-01. Private inputs and exploratory comparisons only. See docs/PKG6_PILOT_SPEC.md."""

import functools
import hashlib
import io
import json
import operator
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from backend.packages.pkg6_relative_strength import analyze_relative_strength

ROOT = Path(__file__).resolve().parents[2]
REG = ROOT / "backend/research/registry/relative_strength"
PLAN = REG / "RS-01.plan.json"
RESULT = REG / "RS-01.result.json"
CACHE = ROOT / "backend/.cache"


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def sources():
    plan = json.loads(PLAN.read_bytes())
    u = json.loads((ROOT / "backend/research/benchmark_universe.json").read_text())["splits"]
    names = functools.reduce(operator.iadd, plan["groups"].values(), [])
    if len(names) != 50 or len(set(names)) != 50 or not set(names) <= set(u["dev"]) or set(names) & set(u["holdout"]):
        raise ValueError("wrong panel")
    for f, v in plan["sha256"].items():
        if digest(ROOT / f) != v:
            raise ValueError("Restore frozen input " + f)
    return plan["groups"]


def industry(kind):
    with zipfile.ZipFile(CACHE / "batch/ff.zip") as z:
        raw = z.read(z.namelist()[0]).decode("latin1").replace("\r", "")
    chunk = raw.split("Average " + kind + " Weighted Returns -- Daily")[1].strip().split("\n\n")[0]
    r = pd.read_csv(io.StringIO(chunk), index_col=0)
    r.index = pd.to_datetime(r.index.astype(str), format="%Y%m%d")
    r = r.loc["1970":].sort_index(axis=1)
    # Only the pre-sample 1971 gap is allowed. Each comparison cancels the earlier index base.
    if r.shape[1] != 49 or (r.loc["1978":] <= -99).any().any():
        raise ValueError("Incomplete industry returns")
    return (1 + r.mask(r <= -99) / 100).cumprod()


def prices(s):
    path = CACHE / ("hist20y" if s == "SPY" else "benchmark20y") / (s + ".json")
    p = pd.DataFrame(json.loads(path.read_bytes()))
    p.index = pd.to_datetime(p.date.str[:10])
    if not p.index.is_unique or not p.index.is_monotonic_increasing:
        raise ValueError(s)
    return p[["adjClose", "adjHigh"]].rename(columns={"adjClose": "close", "adjHigh": "high"}).loc["2013":]


def windows(p, start):
    if (
        not p.index.is_monotonic_increasing
        or not p.index.is_unique
        or not np.isfinite(p.loc[str(start - 1) :]).all().all()
    ):
        raise ValueError("Calendar or price gap")
    first = np.flatnonzero(~p.index.to_period("M").duplicated())
    # At prior month end t, formation runs t-12 through t-1. Entry is first day of t+1.
    picks = np.flatnonzero((p.index[first[:-1] - 1].year >= start) & (first[:-1] > 0))
    assert picks.min() >= 12
    j = first[picks] - 1
    enter = first[picks]
    exit_ = first[picks + 1]
    x = p.to_numpy()
    ix = p.index[j]
    rank = pd.DataFrame(x[first[picks - 1] - 1] / x[first[picks - 12] - 1] - 1, index=ix, columns=p.columns)
    y = pd.DataFrame(x[exit_] / x[enter] - 1, index=ix, columns=p.columns)
    assert np.isfinite(rank).all().all() and np.isfinite(y).all().all()
    return rank, y


def daily_score(p, h, spy):
    rs = p.div(spy, axis=0)
    mf = 100 * (rs / rs.rolling(252).mean() - 1)

    def rounded(x):
        return round(float(x), 2)

    excess = (100 * p.pct_change(63)).sub(100 * spy.pct_change(63), axis=0).map(rounded)
    dist = (p / h.rolling(252).max() - 1) * 100
    return (mf + 0.35 * excess + 0.25 * dist).map(rounded)


def select(scores, n, ascending=False):
    assert list(scores.columns) == sorted(scores.columns) and scores.notna().all().all()
    return (scores.rank(axis=1, method="first", ascending=ascending) <= n).astype(float) / n


def baskets(scores, n, groups):
    hi, lo, ref = [scores * 0.0 for _ in range(3)]
    for g in groups:
        hi[g] = select(scores[g], n) / len(groups)
        lo[g] = select(scores[g], n, True) / len(groups)
        ref[g] = 1 / (len(groups) * len(g))
    np.testing.assert_allclose([a.sum(axis=1) for a in (hi, lo, ref)], 1.0)
    return hi, lo, ref


def portfolio(w, y, bps):
    if not (w.index.equals(y.index) and w.columns.equals(y.columns)):
        raise ValueError("Misaligned weights")
    if w.min().min() < 0 or w.sum(axis=1).max() > 1 + 1e-10:
        raise ValueError("Invalid allocation")
    r = (w * y).sum(axis=1)
    drift = (w * (1 + y)).div(1 + r, axis=0)
    traded = (w - drift.shift(1, fill_value=0)).abs().sum(axis=1)
    traded.iloc[-1] += (w.iloc[-1] * (1 + y.iloc[-1])).sum()
    net = r - traded * (bps / 10000)
    wealth = np.r_[1.0, (1 + net).cumprod().values]
    return net, {
        "cagr": float(wealth[-1] ** (12 / len(r)) - 1),
        "drawdown": float((wealth / np.maximum.accumulate(wealth) - 1).min()),
        "exposure": float(w.sum(axis=1).mean()),
        "monthly_traded": float(traded.mean()),
        "positive": float((net > 0).mean()),
    }


def compare(w, ref, y, splits):
    skills = {}
    for cost in (0, 25, 10):
        a, portfolio_stats = portfolio(w, y, cost)
        b, benchmark = portfolio(ref, y, cost)
        diff = a - b
        skills[str(cost)] = float(diff.mean())
    n = len(diff)
    starts = np.random.default_rng(601).integers(n, size=(5000, (n + 5) // 6))
    idx = ((starts[:, :, None] + np.arange(6)) % n).reshape(5000, -1)[:, :n]
    ci = np.quantile(diff.to_numpy()[idx].mean(axis=1), [0.025, 0.975]).tolist()
    periods = [
        {"start": str(g.index[0].date()), "end": str(g.index[-1].date()), "n": len(g), "gap": float(g.mean())}
        for _, g in diff.groupby(np.searchsorted(splits, diff.index.year, side="right"))
    ]
    return {
        "n": n,
        "start": str(y.index[0].date()),
        "last_signal": str(y.index[-1].date()),
        "gap": skills["10"],
        "by_cost_bp": skills,
        "ci": ci,
        "beats": float((diff > 0).mean()),
        "wins_while_down": float(((diff > 0) & (a < 0)).mean()),
        "portfolio": portfolio_stats,
        "benchmark": benchmark,
        "blocks": periods,
    }


def study(groups):
    out = {}
    for kind in ["Value", "Equal"]:
        x, y = windows(industry(kind), 1980)
        hi, lo, all_ = baskets(x, 10, [list(x.columns)])
        for suffix, ref in [("all", all_), ("bottom", lo)]:
            out["industry_" + kind.lower() + "_" + suffix] = compare(hi, ref, y, [1992, 2004, 2016])
    spy = prices("SPY")
    bars = {s: prices(s).reindex(spy.index) for s in sorted(functools.reduce(operator.iadd, groups.values(), []))}
    p, h = [pd.DataFrame({s: a[f] for s, a in bars.items()}) for f in ["close", "high"]]
    assert np.isfinite(h).all().all()
    skip, y = windows(p, 2014)
    score = daily_score(p, h, spy.close).loc[y.index]
    # Compare every name with the original package on the first and last formation dates.
    for d in [y.index[0], y.index[-1]]:
        for s in p:
            res = analyze_relative_strength(bars[s].loc[:d], spy.loc[:d], "daily")
            assert score.at[d, s] == res.metrics["rs_score_raw"], (s, d)
    splits = [2017, 2020, 2023]
    for name, rank in [("pkg6", score), ("skip", skip)]:
        for variant, n, sets in [("sectors", 2, list(groups.values())), ("pooled", 12, [list(p.columns)])]:
            hi, lo, ref = baskets(rank, n, sets)
            key = name + "_" + variant
            out[key] = compare(hi, ref, y, splits)
            out[key + "_bottom"] = compare(hi, lo, y, splits)
            if key == "pkg6_sectors":
                filtered = hi * (p > p.rolling(200).mean()).loc[y.index]
                same = hi.mul(filtered.sum(axis=1), axis=0)
                out["trend_vs_full"] = compare(filtered, hi, y, splits)
                out["trend_vs_matched"] = compare(filtered, same, y, splits)
                out["trend_vs_peers"] = compare(filtered, ref, y, splits)
    return out


def run():
    groups = sources()
    report = {
        "plan_sha256": digest(PLAN),
        "engine_sha256": digest(Path(__file__)),
        "study": "RS-01",
        "evaluated_holdout": False,
        "verdict": "EXPLORATORY",
        "results": study(groups),
    }
    if RESULT.exists():
        if json.loads(RESULT.read_text()) != report:
            raise ValueError("Changed trial. Preserve RS-01 and register a new study.")
        print("Exact RS-01 replay")
    else:
        with RESULT.open("x") as f:
            f.write(json.dumps(report, allow_nan=False, indent=2) + "\n")
    for k, v in report["results"].items():
        print(k, v["n"], round(v["gap"] * 10000, 1), [round(x * 10000, 1) for x in v["ci"]], round(v["beats"] * 100, 1))


if __name__ == "__main__":
    run()
