"""Independent ETF event audit plus post-score diagnostics. No changes to RS-03."""

import datetime as dt
import json
from statistics import mean

import numpy as np
import pandas as pd

from . import industry_rotation as parent
from . import leadership_transitions as study
from .industry_rotation import require


def rebuild():
    """Reconstruct month-ends from raw timestamps without using the scoring functions."""
    plan = json.loads(parent.PLAN.read_bytes())
    close = {}
    volume = {}
    for symbol in sorted(plan["universe"]):
        file = parent.DIR / (symbol + ".json")
        require(parent.digest(file) == plan["inputs"][file.name]["sha256"], symbol)
        t = json.loads(file.read_bytes())["chart"]["result"][0]
        dates = [dt.datetime.fromtimestamp(x, dt.UTC).date().isoformat() for x in t["timestamp"]]
        close[symbol] = dict(zip(dates, t["indicators"]["adjclose"][0]["adjclose"], strict=True))
        volume[symbol] = dict(zip(dates, t["indicators"]["quote"][0]["volume"], strict=True))
    dates = sorted(d for d in set.intersection(*(set(c) for c in close.values())) if "2015" <= d <= plan["cutoff"])
    last = {d[:7]: d for d in dates}
    first = {d[:7]: d for d in dates[::-1]}
    months = sorted(last)
    ranks = []
    for j in range(11, len(months) - 1):
        left, right = last[months[j - 11]], last[months[j]]
        score = {s: a[right] / a[left] for s, a in close.items() if volume[s][left] and volume[s][right]}
        ranks.append({s: n + 1 for n, s in enumerate(sorted(score, key=lambda s: (-score[s], s)))})
    rows = []
    snapshots = []
    for i in range(2, len(ranks)):
        j = i + 11
        done = i + 3 < len(ranks)
        snap = {"date": last[months[j]], "alerts": []}
        if done:
            start, end = first[months[j + 1]], first[months[j + 4]]
            gross = {s: close[s][end] / close[s][start] for s in ranks[i]}
        for s, c in ranks[i].items():
            a = ranks[i - 2].get(s)
            b = ranks[i - 1].get(s)
            if a is None or b is None:
                continue
            flags = {}
            if 5 <= c <= 9:
                flags["EARLY"] = b >= 10
                if b - c >= 2:
                    flags["ACCEL"] = a > b and a - b < b - c
            elif c <= 4:
                flags["FADE"] = b < c
            for rule, alert in flags.items():
                complete = done and all(s in m for m in ranks[i + 1 : i + 4])
                path = [m[s] for m in ranks[i + 1 : i + 4]] if complete else []
                hit = any((x > 4 if rule == "FADE" else x <= 4) for x in path)
                if alert:
                    snap["alerts"].append([rule, s, a, b, c, path])
                if not done:
                    continue
                funds = mean(gross.values())
                picked, held = (funds, gross[s]) if rule == "FADE" else (gross[s], funds)
                rows.append((i, rule, s, c, alert, complete, hit, 10000 * (picked * 0.999 / 1.001 - held)))
        snapshots.append(snap)
    return pd.DataFrame(rows, columns=["i", "rule", "symbol", "rank", "alert", "complete", "hit", "gap"]), snapshots


def linear_lift(g, adjust_month):
    cols = ["rank", "i"] if adjust_month else ["rank"]
    dummy = pd.get_dummies(g[cols].astype(str), drop_first=True, dtype=float)
    X = np.column_stack([np.ones(len(g)), g.alert, dummy])
    return float(np.linalg.lstsq(X, g.hit.to_numpy(dtype=float), rcond=None)[0][1])


def review():
    data, snaps = rebuild()
    main = json.loads(study.RESULT.read_bytes())
    path = study.AUDIT / "episodes.csv"
    require(study.digest(path) == main["audit_sha256"], "Audit changed")
    keys = ["i", "rule", "symbol"]
    engine = pd.read_csv(path).set_index(keys).sort_index()
    actual = data.set_index(keys).sort_index()
    pd.testing.assert_frame_equal(
        engine[["rank", "alert", "complete", "hit"]], actual[["rank", "alert", "complete", "hit"]]
    )
    # Resample whole calendar blocks, including months with no alerts.
    rng = np.random.default_rng(1603)
    n = main["n_months"]
    starts = rng.integers(n, size=(10000, (n + 5) // 6))
    ids = ((starts[:, :, None] + np.arange(6)) % n).reshape(10000, -1)[:, :n]
    reviews = {}
    for name, record in main["signals"].items():
        t = data[data.rule == name]
        full = t[t.complete]
        exposed = t[t.alert]
        np.testing.assert_allclose(linear_lift(full, False), record["matched"]["lift"], atol=1e-12)
        np.testing.assert_allclose(exposed.gap.mean(), record["economic"]["universe_3m_10bp"]["gap_bp"], atol=1e-10)
        by = exposed.groupby("i").gap.agg(["sum", "count"]).reindex(range(2, n + 2), fill_value=0)
        dist = by["sum"].to_numpy()[ids].sum(axis=1) / by["count"].to_numpy()[ids].sum(axis=1)
        pairs = []
        for _, m in full.groupby("i"):
            ref = m.loc[~m.alert, "rank"].to_list()
            if not ref:
                continue
            for rank in m.loc[m.alert, "rank"]:
                peer = min(ref, key=lambda x: (abs(x - rank), x))
                if abs(peer - rank) <= 2:
                    pairs.append(rank - peer)
        require(len(pairs) == record["nearby"]["pairs"], "Peer count")
        reviews[name] = {
            "controls_better": int(sum(x > 0 for x in pairs)),
            "controls_worse": int(sum(x < 0 for x in pairs)),
            "rank_and_month_lift": linear_lift(full, True),
            "trade_ci95_bp": np.quantile(dist, [0.025, 0.975]).tolist(),
        }
    info = {"status": "Post-score diagnostics only", "observations_verified": len(data), "checks": reviews}
    saved = json.dumps(info, allow_nan=False, indent=2) + "\n"
    out = study.REG / "RS-03.review.json"
    if out.exists():
        prior = json.loads(out.read_text())
        require(prior["observations_verified"] == len(data), "Mismatched records")
        for name, row in reviews.items():
            for field, value in row.items():
                np.testing.assert_allclose(prior["checks"][name][field], value, rtol=0, atol=1e-10)
    else:
        with out.open("x") as f:
            f.write(saved)
    (study.AUDIT / "snapshot.json").write_text(json.dumps(snaps))
    print(saved)


if __name__ == "__main__":
    review()
