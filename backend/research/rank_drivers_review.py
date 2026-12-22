"""Recheck ETF drivers independently and report exploratory return sensitivity."""

import json
from statistics import mean

import numpy as np
import pandas as pd

from . import leadership_review as review
from . import rank_drivers as study
from .industry_rotation import require


def verify_label(t, prices):
    def pos(x, y):
        return 1 + sorted(prices, key=lambda s: (-prices[s][y] / prices[s][x], s)).index(t.symbol)

    a, b, c, d = pos(0, 2), pos(1, 2), pos(0, 3), pos(1, 3)
    require((a, b, c, d) == (t.A, t.B, t.C, t.D), "Endpoint ranks")
    require(t.new + t.expiry == a - d and t.new - t.expiry == b - c, "Contribution accounting")

    def beats(x):
        vals = {s: prices[s][x + 1] / prices[s][x] for s in prices}
        return vals[t.symbol] > mean(vals.values())

    label = "Mixed"
    if a != t.prior or d != t.current:
        label = "Unmatched"
    elif b > c and beats(2):
        sign = np.sign(prices[t.symbol][3] - prices[t.symbol][2])
        label = {-1: "Defensive", 0: "Mixed", 1: "Fresh"}[sign]
    elif c > b and prices[t.symbol][1] / prices[t.symbol][0] < mean(row[1] / row[0] for row in prices.values()):
        label = "Expiry"
    return label


def verify():
    saved = json.loads(study.RESULT.read_bytes())
    path = study.AUDIT / "events.csv"
    require(study.rs.digest(path) == saved["audit_sha256"], "RS-04 local audit mismatch")
    table = pd.read_csv(path)
    raw, _ = review.rebuild()
    prior = raw[(raw.rule == "EARLY") & raw.alert].set_index(["i", "symbol"])
    require(
        set(prior.index) == set(zip(table.i, table.symbol, strict=True)) and len(prior) == len(table), "Crossing drift"
    )
    p, v, _, _ = study.rs.etf.load()
    end = p.groupby(p.index.to_period("M")).tail(1)
    for t in table.itertuples():
        k = end.index.get_loc(pd.Timestamp(t.date))
        dates = end.index[[k - 12, k - 11, k - 1, k]]
        prices = {s: end.loc[dates, s].tolist() for s in end if min(v.loc[dates, s]) > 0}

        label = verify_label(t, prices)
        outcome = prior.loc[(t.i, t.symbol)]
        require(t.group == label and t.hit == outcome.hit and abs(t.gap - outcome.gap) < 1e-7, "Alert disagreement")
    matched = table[table.group != "Unmatched"]
    stats = {}
    for group in study.GROUPS:
        comp = matched.assign(alert=matched.group == group)
        a = comp[comp.alert]
        record = saved["etf"]["groups"][group]
        np.testing.assert_allclose(review.linear_lift(comp, False), record["matched"]["lift"], atol=1e-10)
        np.testing.assert_allclose(a.gap.mean(), record["switch"]["10"]["gap_bp"], atol=1e-7)
        years = a.date.str[:4].astype(int)
        net = (1 + a.fund) * 0.999 / 1.001 - 1
        omit = [a.loc[a.symbol != s, "gap"].mean() for s in a.symbol.unique()]
        eras = []
        for start, stop in [(2016, 2018), (2019, 2021), (2022, 2024), (2025, 2026)]:
            g = a.loc[years.between(start, stop), "gap"]
            eras.append({"start": start, "n": len(g), "mean_bp": float(g.mean()), "wins": int((g > 0).sum())})
        stats[group] = {
            "median_bp": float(a.gap.median()),
            "wins": int((a.gap > 0).sum()),
            "net_losses": int((net < 0).sum()),
            "wins_with_net_loss": int(((a.gap > 0) & (net < 0)).sum()),
            "without_best_five_bp": float(a.gap.sort_values().iloc[:-5].mean()),
            "omit_one_fund_range_bp": [float(min(omit)), float(max(omit))],
            "eras": eras,
        }
    result = {"status": "Post-score diagnostics only", "verified": len(table), "groups": stats}
    text = json.dumps(result, indent=2, allow_nan=False) + "\n"
    output = study.rs.REG / "RS-04.review.json"
    if output.exists():
        require(output.read_text() == text, "Review changed")
    else:
        with output.open("x") as f:
            f.write(text)
    print(text)


if __name__ == "__main__":
    verify()
