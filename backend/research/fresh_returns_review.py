"""Independent share accounting for RS-05. Uses the same frozen input panels."""

import itertools
import json

import numpy as np
import pandas as pd

from . import fresh_returns as study
from .industry_rotation import require


def account_path(x, fills, target, passive, h):
    """Compute each portfolio as a sum of separately managed share lots."""
    path = np.zeros(len(x))
    start = np.zeros(len(fills) - 1)
    for offset in range(h):
        shares = np.zeros(x.shape[1])
        renew = sorted({0, *range(offset, len(fills) - 1, h), len(fills) - 1})
        for i, j in itertools.pairwise(renew):
            a, b = fills[i], fills[j]
            w = target[i] if i >= offset else passive[0]
            held = shares * x[a]
            cash = held.sum() if i else 1 / h
            lo, hi = 0.0, cash
            for _ in range(48):
                test = (lo + hi) / 2
                due = test + np.abs(test * w - held).sum() / 1000
                if due > cash:
                    hi = test
                else:
                    lo = test
            shares = w * lo / x[a]
            path[a + 1 : b + 1] += x[a + 1 : b + 1] @ shares
            start[i:j] += x[fills[i:j]] @ shares
    # Daily valuations before and after each renewal and the final sale.
    path[fills[0]] = 1.0
    end = path[fills[-1]] * 0.999
    daily = np.r_[np.insert(path, fills[:-1] + 1, start)[fills[0] : fills[-1] + len(start) + 1], end]
    values = np.r_[path[fills[:-1]], end]
    return np.diff(values) / values[:-1], (daily / np.maximum.accumulate(daily) - 1).min()


def early_check(p, signals, flags):
    end = p.groupby(p.index.to_period("M")).tail(1).to_numpy()

    def rank(x):
        return np.argsort(np.argsort(-x, kind="stable")) + 1

    for i, t in enumerate(range(13, len(end) - 1)):
        a, b, c, d = end[[t - 12, t - 11, t - 1, t]]
        old = rank(c / a)
        now = rank(d / b)
        changes = (old - rank(d / a) + rank(c / b) - now) / 2
        expired = old - now - changes
        recent = d / c
        mask = (old > 21) & (now <= 21) & (now > 9) & (changes > expired) & (recent > 1) & (recent > recent.mean())
        np.testing.assert_array_equal(signals.iloc[i], now)
        np.testing.assert_array_equal(mask, flags["Fresh"][i])
    return len(end) - 14


def main():
    result = json.loads(study.RESULT.read_text())
    for key, sha in result["audits"].items():
        require(study.rs.digest(study.AUDIT / (key + ".csv")) == sha, "Ledger mismatch")
    monthly = pd.read_csv(study.AUDIT / "monthly.csv")
    events = pd.read_csv(study.AUDIT / "events.csv")
    checked = {}
    for name, p, v in study.panels():
        signals, fills, flags, w = study.formation(p, v)
        if name == "Historical":
            require(early_check(p, signals, flags) == len(signals), "Early calendar")
        x = p.to_numpy()
        m = monthly[monthly.panel == name]
        e = events[events.panel == name]
        for h in study.HORIZONS:
            part = m[m.h == h]
            stats = result["panels"][name]["horizons"][str(h)]["costs"]["10"]
            for kind in w:
                returns, dd = account_path(x, fills, w[kind], w["Passive"], h)
                np.testing.assert_allclose(returns, part[kind], rtol=0, atol=1e-10)
                require(abs(stats[kind]["daily_dd"] - dd) < 1e-10, "Daily drawdown")
        for row in e.itertuples():
            a, b = fills[row.i], fills[row.i + row.h]
            growth = x[b] / x[a]
            net = growth[p.columns.get_loc(row.symbol)] * 999 / 1001 - 1
            basket = growth[w["Passive"][row.i] > 0].mean() - 1
            require(abs(row.net - net) < 1e-10 and abs(row.gap - net + basket) < 1e-10, "Event return")
        checked[name] = {"monthly_returns": len(m) * 3, "drawdowns": 9, "events": len(e)}
    text = json.dumps(checked, indent=2) + "\n"
    out = study.rs.REG / "RS-05.review.json"
    if out.exists():
        require(out.read_text() == text, "RS-05 verification changed")
    else:
        with out.open("x") as f:
            f.write(text)
    print(text)


if __name__ == "__main__":
    main()
