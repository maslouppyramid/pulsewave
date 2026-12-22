"""RS-10. Standalone exploratory monitoring rule and evaluation."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import package_review as study
from . import price_studies as price
from .industry_rotation import require
from .relative_strength_study import REG, ROOT, digest

SPEC = ROOT / "docs/RS-10_SPEC.md"
RESULT = REG / "RS-10.result.json"


def strength(closes):
    """Closing distance in daily volatility units. Caller supplies 64 consecutive completed closes."""
    p = np.asarray(closes, dtype=float)
    if len(p) != 64 or not np.isfinite(p).all() or not (p > 0).all():
        return None
    vol = (p[1:] / p[:-1] - 1).std(ddof=1)
    if vol <= 1e-12:
        return None
    return float((p[-1] / p[:-1].max() - 1) / vol)


def metrics(t):
    clean = (~t.false5) & t.held
    return {
        "n": len(t),
        "failure": float(t.false5.mean()),
        "held": float(t.held.mean()),
        "clean": float(clean.mean()),
        "continued": float(t.continuation.mean()),
        "profit": float(t.positive.mean()),
        "gap": float(t.gap.mean()),
        "beat": float((t.gap > 0).mean()),
    }


def analyze(t, modern):
    flag = t.units >= 1
    large = t[flag]
    small = t[~flag]
    months = pd.period_range(t.index.min(), t.index.max(), freq="M").astype(str)
    stats = {
        "large": metrics(large),
        "small": metrics(small),
        "n": len(t),
        "reduction": float(small.false5.mean() - large.false5.mean()),
        "interval": price.bounds(small.false5.astype(float), months, ref=large.false5.astype(float))["ci"],
        "hidden": float((small.held & ~small.false5).sum() / (t.held & ~t.false5).sum()),
    }
    if modern:
        for name, pool in [("large", large), ("small", small)]:
            yes = pool.both.eq(True)
            stats[name]["with_both"] = metrics(pool[yes])
            stats[name]["without_both"] = metrics(pool[~yes])
    return stats


def data():
    src = json.loads(study.RESULT.read_text())
    for name, c, _, _, mapping in price.panels():
        path = price.AUDIT / (name + ".csv")
        require(digest(path) == src["audits"][name], "RS-07 ledger mismatch")
        g = pd.read_csv(path)
        t = g.loc[(g.kind == "break") & (g.k == 63) & (g.h == 21)].copy()
        t.index = t.date.str[:7]
        units = []
        for row in t.itertuples():
            i = c.index.get_loc(row.date)
            units.append(strength(c[row.stock].iloc[i - 63 : i + 1]))
        t["units"] = units
        require((t.units > 0).all() and np.allclose(t.units, -t.distance / t.risk), "Check eligibility")
        t["positive"] = t.net > 0
        yield name, t, c, mapping


def main():
    doc = {
        "study": "RS-10",
        "scope": "post-score monitoring only",
        "parent_sha256": digest(study.RESULT),
        "spec_sha256": digest(SPEC),
        "engine_sha256": digest(Path(__file__)),
        "evaluated_holdout": False,
    }
    for name, t, _, m in data():
        doc[name] = analyze(t, bool(m))
    eligible = all(
        doc[k]["large"]["n"] >= 100 and doc[k]["reduction"] >= 0.1 and doc[k]["interval"][0] > 0
        for k in ("main", "early")
    )
    doc["decision"] = "OBSERVATIONAL_BETA" if eligible else "RESEARCH_ONLY"
    text = json.dumps(doc, indent=2, allow_nan=False) + "\n"
    if RESULT.exists():
        require(RESULT.read_text() == text, "Review changed")
    else:
        with RESULT.open("x") as out:
            out.write(text)
    print(text)


if __name__ == "__main__":
    main()
