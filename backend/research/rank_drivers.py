"""RS-04. Research only. See docs/RS-04_SPEC.md for the registered comparisons."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import leadership_transitions as rs
from .industry_rotation import require

PLAN = rs.REG / "RS-04.plan.json"
RESULT = rs.REG / "RS-04.result.json"
AUDIT = rs.CACHE / "rs04"
GROUPS = ("Fresh", "Defensive", "Expiry", "Mixed")


def split(a, b, c, d):
    """Shapley contributions in rank places, adding and dropping in both orders."""
    return ((a - c) + (b - d)) / 2, ((a - b) + (c - d)) / 2


def label(new, expiry, recent, peers, old, old_peers):
    if new > expiry and recent > peers:
        if recent > 0:
            return "Fresh"
        if recent < 0:
            return "Defensive"
    if expiry > new and old < old_peers:
        return "Expiry"
    return "Mixed"


def drivers(p, v, r, french=False):
    """Compute classifications using only endpoint information available by each close."""
    end = p.index[~p.index.to_period("M").duplicated(keep="last")]
    prices = p.loc[end] if v is None else p.loc[end].where(v.loc[end] > 0)
    points = [prices.shift(k).loc[r.index] for k in (12, 11, 1, 0)]
    valid = np.isfinite(np.stack(points)).all(axis=0)
    left, start, prev, now = [x.where(valid) for x in points]
    ranks = [
        x.rank(axis=1, method="first", ascending=False) for x in (prev / left, prev / start, now / left, now / start)
    ]
    new, expiry = split(*ranks)
    old, recent = start / left - 1, now / prev - 1

    def others(x):
        return x.rsub(x.sum(axis=1), axis=0).div(x.count(axis=1) - 1, axis=0)

    frames = [*ranks, new, expiry, recent, others(recent), old, others(old)]
    names = ["A", "B", "C", "D", "new", "expiry", "recent", "peers", "old", "old_peers"]
    i, j = np.nonzero(rs.classify(r, "EARLY", french)[1].to_numpy())
    table = pd.DataFrame({k: m.to_numpy()[i, j] for k, m in zip(names, frames, strict=True)})
    table["i"], table["j"] = i, j
    table["symbol"] = r.columns[j]
    table["date"] = r.index[i].strftime("%Y-%m-%d")
    table["prior"] = r.to_numpy()[i - 1, j].astype(int)
    table["current"] = r.to_numpy()[i, j].astype(int)
    table["group"] = [label(*x) for x in table[names[4:]].itertuples(index=False, name=None)]
    unmatched = (table.A != table.prior) | (table.D != table.current)
    table.loc[unmatched, "group"] = "Unmatched"
    require((table.new + table.expiry == table.A - table.D).all(), "Incomplete attribution")
    return table


def intervals(events, n):
    monthly = events.groupby("i").gap.agg(["sum", "count"]).reindex(range(2, n + 2), fill_value=0)
    starts = np.random.default_rng(603).integers(n, size=(10000, (n + 5) // 6))
    idx = ((starts[:, :, None] + np.arange(6)) % n).reshape(10000, -1)[:, :n]
    num = monthly["sum"].to_numpy()[idx].sum(axis=1)
    den = monthly["count"].to_numpy()[idx].sum(axis=1)
    use = den > 0
    return np.quantile(num[use] / den[use], [0.025, 0.975]).tolist() if use.any() else [None, None]


def score(r, tags, y=None):
    french = y is None
    rows = rs.panel(r, "EARLY", french)
    ordinary = rows[~rows.alert & rows.complete]
    all_alerts = rows[rows.alert].merge(tags, on=["i", "j", "symbol"], validate="one_to_one")
    require(len(all_alerts) == int(rows.alert.sum()) and all_alerts.complete.all(), "Check crossing coverage")
    n = len(r) - 5
    out = {
        "crossings": len(all_alerts),
        "hits": int(all_alerts.hit.sum()),
        "unmatched": int(all_alerts.group.eq("Unmatched").sum()),
        "groups": {},
    }
    if not french:
        fund = y[3].to_numpy()[all_alerts.i, all_alerts.j]
        basket = y[3].where(r.notna()).mean(axis=1).to_numpy()[all_alerts.i]
        require(np.isfinite([fund, basket]).all(), "Missing trade")
        all_alerts["fund"], all_alerts["basket"] = fund, basket
        all_alerts["gap"] = 10000 * ((1 + fund) * 0.999 / 1.001 - (1 + basket))
    t = all_alerts[all_alerts.group != "Unmatched"].copy()
    for group in (*GROUPS, "All"):
        t["alert"] = t.group.eq(group)
        a = t[t.alert] if group != "All" else all_alerts
        record = {
            "n": len(a),
            "hits": int(a.hit.sum()),
            "at_three": int(a.at_three.sum()),
            "old_losses": int((a.old < 0).sum()),
            "months": int(a.i.nunique()),
            "funds": int(a.symbol.nunique()),
        }
        if group != "All":
            cells = rs.counts(t, n)
            record.update(
                alerts=len(a),
                controls=len(t) - len(a),
                matched=rs.contrast(cells),
                ordinary=rs.contrast(rs.counts(pd.concat([a, ordinary]), n)),
            )
            if group != "Mixed":
                record.update(rs.bootstrap(cells))
                if not french:
                    record["suppressed"] = rs.contrast(rs.counts(rs.cooldown(t), n))
                    eras = []
                    for start, stop in [(2016, 2018), (2019, 2021), (2022, 2024), (2025, 2026)]:
                        years = r.index[2:-3].year
                        block = cells[(years >= start) & (years <= stop)]
                        eras.append(dict(start=start, n=int(block[:, :, 0].sum()), **rs.contrast(block)))
                    record["periods"] = eras
                    record["verdict"], record["support_issues"] = rs.verdict(record)
        if not french and len(a):
            record["switch"] = {
                str(bp): rs.trade(a.fund.to_numpy(), a.basket.to_numpy(), False, bp) for bp in (0, 10, 25)
            }
            record["switch_ci95_bp"] = intervals(a, n)
        out["groups"][group] = record
    return out, all_alerts


def main():
    for name, sha in json.loads(PLAN.read_text())["source_hashes"].items():
        require(rs.digest(rs.ROOT / name) == sha, "Restore " + name)
    r, y, earlier = rs.inputs()
    p, v, _, _ = rs.etf.load()
    tags = drivers(p, v, r)
    primary, events = score(r, tags, y)
    require((primary["crossings"], primary["hits"]) == (138, 41), "RS-03 mismatch")
    require(
        abs(primary["groups"]["All"]["switch"]["10"]["gap_bp"] - 40.522197451059746) < 1e-8, "RS-03 economic mismatch"
    )
    prices = rs.pilot.industry("Value").loc["1978-12":"2016-01"]
    history, _ = score(earlier, drivers(prices, None, earlier, True))
    audit = events.to_csv(index=False, float_format="%.12g")
    unscored = tags[tags.i >= len(r) - 3]
    result = {
        "study": "RS-04",
        "evaluated_holdout": False,
        "plan_sha256": rs.digest(PLAN),
        "engine_sha256": rs.digest(Path(__file__)),
        "audit_sha256": hashlib.sha256(audit.encode()).hexdigest(),
        "etf": primary,
        "earlier_49": history,
        "unscored": unscored[["date", "symbol", "prior", "current", "group", "new", "expiry"]].to_dict("records"),
    }
    saved = json.dumps(result, allow_nan=False, indent=2) + "\n"
    if RESULT.exists():
        require(RESULT.read_text() == saved, "Changed RS-04. Preserve and register a new ID.")
        print("Exact RS-04 replay")
    else:
        with RESULT.open("x") as out:
            out.write(saved)
    AUDIT.mkdir(exist_ok=True)
    (AUDIT / "events.csv").write_text(audit)
    for name, study in [("ETF", primary), ("French", history)]:
        print(name, study["crossings"], study["hits"], study["unmatched"])
        for key, s in study["groups"].items():
            print(key, s["n"], s["hits"], s.get("matched"), s.get("family"), s.get("verdict"))
    print(result["unscored"])


if __name__ == "__main__":
    main()
