"""Recheck RS-07 to RS-09 and diagnose starting distance. Post-score only."""

import json

import numpy as np
import pandas as pd

from . import package_review as study
from . import price_studies as price
from .industry_rotation import require
from .relative_strength_study import REG, digest


def validate(t, c, o, v, m):
    # Reconstruct the events from direct windows, grouped by company.
    count = 0
    for name, x in t.groupby("stock"):
        p = c[name].to_numpy()
        opens = o[name].to_numpy()
        for k, g in x.groupby("k"):
            prior = np.full(len(c), np.nan)
            prior[k:] = np.lib.stride_tricks.sliding_window_view(p[:-1], k).max(axis=1)
            prev = np.roll(p, 1)
            masks = {
                "near": (prev < 0.98 * prior) & (p >= 0.98 * prior) & (p <= prior),
                "far": (prev < 0.95 * prior) & (p >= 0.95 * prior) & (p < 0.98 * prior),
                "break": p > prior,
            }
            if k == 63 and m:
                f = c[m[name]].to_numpy()
                s = c.SPY.to_numpy()
                masks["laggard"] = np.r_[
                    np.zeros(63, dtype=bool),
                    (f[63:] / f[:-63] > s[63:] / s[:-63])
                    & (p[63:] / p[:-63] < f[63:] / f[:-63])
                    & (p[63:] / p[42:-21] < f[63:] / f[42:-21]),
                ]
                masks["resilient"] = np.r_[
                    np.zeros(21, dtype=bool),
                    (p[21:] < p[:-21]) & (p[21:] / p[:-21] > s[21:] / s[:-21]) & (p[21:] / p[:-21] > f[21:] / f[:-21]),
                ]
            for kind, mask in masks.items():
                accepted = []
                for i in np.flatnonzero(mask):
                    if not mask[i - 1] and (not accepted or i - accepted[-1] >= 21):
                        accepted.append(i)
                for h in [21, 63] if kind == "break" else [21]:
                    expected = [i for i in accepted if i + h < len(c) and c.index[i].year > c.index[0].year]
                    a = g[(g.kind == kind) & (g.h == h)]
                    require(c.index.get_indexer(pd.to_datetime(a.date)).tolist() == expected, "Event timing")
            spy = c.SPY.to_numpy()
            so = o.SPY.to_numpy()
            for r in g.itertuples():
                i = c.index.get_loc(r.date)
                j = i + r.h
                level = max(p[i - k : i])
                asset = p[j] / opens[i + 1]
                bench = spy[j] / so[i + 1]
                if r.kind in ("laggard", "resilient"):
                    bench = c[m[name]].iloc[j] / o[m[name]].iloc[i + 1]
                    if r.kind == "laggard":
                        asset, bench = bench, asset
                require(abs(asset * 999 / 1001 - bench - r.gap) < 1e-9, "Excess mismatch")
                delay = next((q - i for q in range(i + 1, j + 1) if p[q] > level), 0)
                require(
                    delay == r.delay and (min(p[i + 1 : i + 6]) <= level) == r.false5 and (p[j] > level) == r.held,
                    "Outcome labels",
                )
                if r.kind == "near" and i + 42 < len(c):
                    q = i + delay + 1
                    switch = (
                        so[q] / so[i + 1] * p[i + 42] / opens[q] * 999 / 1001 - spy[i + 42] / so[i + 1] if delay else 0
                    )
                    require(abs(switch - r.wait) < 1e-9, "Waiting path")
                if k == 63 and r.kind == "break":
                    vol = v[name].iloc[i - 20 : i].median()
                    require((v[name].iloc[i] >= 1.5 * vol) == r.volume, "Volume")
                    if m:
                        ratio = p[i - 63 : i + 1] / f[i - 63 : i + 1]
                        require(
                            (ratio[-1] > max(ratio[:-1])) == r.industry and (r.volume and r.industry) == r.both, "Ratio"
                        )
                count += 1
    require(count == len(t), "Record count")
    return count


def match(t):
    # Fixed half-daily-volatility bands, then separate by era. Compare like starting distances.
    x = t.copy()
    x["clearance"] = -x.distance / x.risk
    x["cell"] = np.digitize(x.clearance, [0.25, 0.5, 0.75, 1.0, 1.5, 2.5, 4]) * 10 + np.digitize(
        x.date.str[:4].astype(int), [2019, 2022, 2025]
    )
    matched = []
    for _, g in x.groupby("cell"):
        a = g[g.both.eq(True)]
        b = g[g.both.eq(False)]
        if not len(a) or not len(b):
            continue
        matched.append(
            [len(a), len(b), a.false5.mean(), b.false5.mean(), a.held.mean(), b.held.mean(), a.gap.mean(), b.gap.mean()]
        )
    rows = np.array(matched)
    weights = rows[:, 0] * rows[:, 1] / (rows[:, 0] + rows[:, 1])
    return {
        "n": rows[:, :2].sum(axis=0).astype(int).tolist(),
        "matched": np.average(rows[:, 2:], axis=0, weights=weights).tolist(),
    }


def subgroup(x):
    return {
        "n": len(x),
        "false": float(x.false5.mean()),
        "retained": float(x.held.mean()),
        "clean": float((~x.false5 & x.held).mean()),
        "median_clearance": float(-x.distance.median()),
        "gap": float(x.gap.mean()),
        "ahead": float((x.gap > 0).mean()),
        "positive": float((x.net > 0).mean()),
    }


def diagnostic(t):
    x = t.loc[(t.k == 63) & (t.kind == "break") & (t.h == 21)].copy()
    selected = x.both.eq(True)
    groups = {
        "both": selected,
        "other": ~selected,
        "volume": x.volume.eq(True) & ~selected,
        "relative": x.industry.eq(True) & ~selected,
        "neither": x.industry.eq(False) & x.volume.eq(False),
    }
    s = {name: subgroup(x[flag]) for name, flag in groups.items()}
    s["matched"] = match(x)
    s["periods"] = []
    for yr, end in [(2016, 2018), (2019, 2021), (2022, 2024), (2025, 2026)]:
        era = x.date.str[:4].astype(int).between(yr, end)
        s["periods"].append({"start": yr, "both": subgroup(x[era & selected]), "other": subgroup(x[era & ~selected])})
    return s


def check_monthly(doc):
    out = {}
    for tag in ("rotation", "ablation"):
        r = pd.read_csv(price.AUDIT / (tag + ".csv"), index_col=0)
        for key, g in doc[tag]["metrics"].items():
            path = np.r_[1.0, np.exp(np.log1p(r[key]).cumsum())]
            np.testing.assert_allclose(
                [path[-1] ** (12 / len(r)) - 1, (path / np.maximum.accumulate(path) - 1).min()],
                [g["growth"], g["drawdown"]],
                atol=1e-9,
            )
        for pair, s in doc[tag]["tests"].items():
            a, b = pair.split("_vs_")
            require(abs((r[a] - r[b]).mean() - s["gap"]) < 1e-9, "Monthly difference")
        out[tag] = int(r.size)
    return out


def main():
    doc = json.loads(study.RESULT.read_bytes())
    for tag, sha in doc["audits"].items():
        require(digest(price.AUDIT / (tag + ".csv")) == sha, "Restore ledger")
    report = {"monthly_cells": check_monthly(doc)}
    for name, c, o, v, m in price.panels():
        t = pd.read_csv(price.AUDIT / (name + ".csv"))
        report[name] = validate(t, c, o, v, m)
        if m:
            report["post_score"] = diagnostic(t)
    record = json.dumps(report, allow_nan=False, indent=2) + "\n"
    file = REG / "RS-07-09.review.json"
    if file.exists():
        require(file.read_text() == record, "Changed review")
    else:
        with file.open("x") as out:
            out.write(record)
    print(record)


if __name__ == "__main__":
    main()
