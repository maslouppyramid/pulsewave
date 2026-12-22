"""Independent checks and post-score matched-period context. Never changes the RS-02 decision."""

import csv
import datetime as dt
import json

from . import industry_rotation as study
from . import relative_strength_study as pilot


def rebalance(holdings, selected, cost):
    """Start with dollar holdings and solve the self-financing equation by bisection."""
    assets = set(holdings) | set(selected)
    available = sum(holdings.values()) if holdings else 1.0
    lo, hi = 0.0, available
    for _ in range(60):
        value = (lo + hi) / 2
        target = {s: value / len(selected) for s in selected}
        commission = cost * sum(abs(target.get(s, 0) - holdings.get(s, 0)) for s in assets)
        if value + commission > available:
            hi = value
        else:
            lo = value
    return target


def check_audit():
    plan = json.loads(study.PLAN.read_bytes())
    report = json.loads(study.RESULT.read_bytes())
    path = study.DIR / "RS-02-audit.csv"
    study.require(study.digest(path) == report["audit_sha256"], "Audit changed")
    prices = {}
    volumes = {}
    for s in plan["universe"]:
        f = study.DIR / (s + ".json")
        study.require(study.digest(f) == plan["inputs"][s + ".json"]["sha256"], s)
        raw = json.loads(f.read_bytes())["chart"]["result"][0]
        dates = [dt.datetime.fromtimestamp(x, dt.UTC).date().isoformat() for x in raw["timestamp"]]
        prices[s] = dict(zip(dates, raw["indicators"]["adjclose"][0]["adjclose"], strict=True))
        volumes[s] = dict(zip(dates, raw["indicators"]["quote"][0]["volume"], strict=True))
    calendar = sorted(set.intersection(*(set(t) for t in prices.values())))
    months = sorted({d[:7] for d in calendar})
    ends = {d[:7]: d for d in calendar}
    first = {d[:7]: d for d in reversed(calendar)}
    with path.open() as f:
        rows = list(csv.DictReader(f))
    study.require(len(rows) == report["scores"]["n"], "Audit count")
    books = {"leader_net": {}, "reference_net": {}}
    curve = []
    for i, row in enumerate(rows):
        j = months.index("2016-01") + i
        start, end = first[months[j + 1]], first[months[j + 2]]
        study.require([ends[months[j]], start, end] == [row[n] for n in ("signal", "entry", "exit")], "Clock")
        left, right = ends[months[j - 12]], ends[months[j - 1]]
        scores = {s: p[right] / p[left] for s, p in prices.items() if volumes[s][left] and volumes[s][right]}
        top = sorted(scores, key=lambda s: (-scores[s], s))[:4]
        study.require(sorted(top) == row["held"].split(","), "Rank")
        point = [end]
        for book, selection in zip(books, [top, sorted(scores)], strict=True):
            old = sum(books[book].values()) or 1.0
            target = rebalance(books[book], selection, 0.001)
            books[book] = {s: amt * prices[s][end] / prices[s][start] for s, amt in target.items()}
            wealth = sum(books[book].values()) * (0.999 if i == len(rows) - 1 else 1)
            study.require(abs(wealth / old - 1 - float(row[book])) < 1e-10, "Net return")
            point.append(round(wealth * 100, 4))
        curve.append(point)
    return rows, curve


def matched(rows):
    """Same dates, cost convention and liquidation boundaries for both universes."""
    pilot.sources()
    p, v, dv, _ = study.load()
    rank, _, y, _ = study.schedule(p, v, dv)
    etf, bench, _ = study.allocate(rank, rank.notna())
    rank49, y49 = pilot.windows(pilot.industry("Value"), 1980)
    leaders, _, base = pilot.baskets(rank49, 10, [list(rank49.columns)])
    dates = y.index[:-1].intersection(y49.index)
    study.require(len(dates) == 128 and str(dates[0].date()) == rows[0]["signal"], "Overlap changed")
    out = {}
    for name, w, ref, r in [("funds", etf, bench, y), ("industries", leaders, base, y49)]:
        stats, _, _, _ = study.compare(w.loc[dates], ref.loc[dates], r.loc[dates])
        out[name] = stats["gap_bp"]
    return {"first": str(dates[0].date()), "last": str(dates[-1].date()), "n": len(dates), **out}


def main():
    rows, curve = check_audit()
    print("All trade dates, selections and both portfolios reproduced.", len(rows))
    result = {"matched_signal_months_bp": matched(rows), "base100_net": [["2016-02-01", 100.0, 100.0], *curve]}
    (study.DIR / "RS-02-context.json").write_text(json.dumps(result, indent=2))
    print(result["matched_signal_months_bp"], curve[-1])


if __name__ == "__main__":
    main()
