"""Frozen batch for the remaining Package 6 development studies."""

import functools
import hashlib
import json
import operator
from pathlib import Path

import numpy as np
import pandas as pd

from . import industry_rotation as rotation
from . import price_studies as price
from . import relative_strength_study as pilot
from .industry_rotation import require
from .relative_strength_study import REG, ROOT, digest

RESULT = REG / "RS-07-09.result.json"


def decision(s, arms, early=None):
    ok = all(a["n"] >= 100 and a["stocks"] >= 20 and a["months"] >= 60 for a in arms)
    if not ok:
        return "INSUFFICIENT_COVERAGE"
    if s["adjusted"][1] < 0.005:
        return "BELOW_MINIMUM"
    if (
        s["gap"] >= 0.005
        and s["adjusted"][0] > 0
        and s["cost25"] > 0
        and sum(v is not None and v > 0 for v in s["eras"]) >= 3
        and (early is None or early > 0)
        and arms[0]["gap"] > 0
    ):
        return "PAPER_CANDIDATE"
    return "INCONCLUSIVE"


def contrast(bundle, a, b, spy):
    series = bundle[a]
    gap = series[10] - bundle[b][10]
    rebound = (spy >= 0.05) & (spy.shift() > -1) & (spy.shift() < 0)
    result = {
        "n": len(gap),
        "gap": float(gap.mean()),
        "free": float((series[0] - bundle[b][0]).mean()),
        "cost25": float((series[25] - bundle[b][25]).mean()),
        "ahead": float((gap > 1e-12).mean()),
        "rebound_n": int(rebound.sum()),
        "rebound_gap": float(gap[rebound].mean()),
        **price.bounds(gap, gap.index, 7),
    }
    if result["n"] < 100:
        result["decision"] = "INSUFFICIENT_COVERAGE"
    elif result["adjusted"][1] < 0.001:
        result["decision"] = "BELOW_MINIMUM"
    elif result["adjusted"][0] > 0 and result["gap"] >= 0.001 and result["cost25"] > 0:
        result["decision"] = "PAPER_CANDIDATE"
    else:
        result["decision"] = "INCONCLUSIVE"
    return result


def capped(w, y, bp):
    """Self-financing account with an uncharged cash position."""
    cash = 1.0
    assets = np.zeros(w.shape[1])
    wealth = [1.0]
    c = bp / 10000
    for target, change in zip(w.values, y.values, strict=True):
        total = cash + assets.sum()
        value = total
        for _ in range(10):
            value = total - c * np.abs(value * target - assets).sum()
        cash = value * (1 - target.sum())
        assets = value * target * (1 + change)
        wealth.append(cash + assets.sum())
    wealth[-1] -= c * assets.sum()
    r = pd.Series(np.diff(wealth) / wealth[:-1], index=w.index)
    return r, {
        "growth": float(wealth[-1] ** (12 / len(w)) - 1),
        "drawdown": float((wealth / np.maximum.accumulate(wealth) - 1).min()),
    }


def funded(weights, y, spy, pairs, legacy=False):
    bundle = {}
    metrics = {}
    for key, w in weights.items():
        bundle[key] = {}
        for bp in (0, 25, 10):
            func = pilot.portfolio if legacy else (capped if key.startswith("cap") else rotation.portfolio)
            ret, stats = func(w, y, bp)
            bundle[key][bp] = ret
        metrics[key] = {
            "growth": stats.get("growth", stats.get("cagr")),
            "drawdown": stats["drawdown"],
            "exposure": float(w.sum(axis=1).mean()),
            "vol": float(ret.std() * np.sqrt(12)),
        }
    table = pd.DataFrame({k: s[10] for k, s in bundle.items()})
    comparisons = {a + "_vs_" + b: contrast(bundle, a, b, spy) for a, b in pairs}
    return {"metrics": metrics, "tests": comparisons}, table


def ablate():
    groups = pilot.sources()
    spy = pilot.prices("SPY")
    bars = {s: pilot.prices(s).reindex(spy.index) for s in sorted(functools.reduce(operator.iadd, groups.values(), []))}
    p, h = [pd.DataFrame({s: a[f] for s, a in bars.items()}) for f in ["close", "high"]]
    _, y = pilot.windows(p, 2014)
    score = pilot.daily_score(p, h, spy.close).loc[y.index]
    ratio = p.div(spy.close, axis=0)
    mf = 100 * (ratio / ratio.rolling(252).mean() - 1)
    change = (100 * p.pct_change(63)).sub(100 * spy.close.pct_change(63), axis=0)

    def rounded(x):
        return round(float(x), 2)

    short = (mf + 0.35 * change.map(rounded)).map(rounded).loc[y.index]
    full, _, ref = pilot.baskets(score, 2, list(groups.values()))
    less = pilot.baskets(short, 2, list(groups.values()))[0]
    sy = pilot.windows(spy[["close"]], 2014)[1].close
    summary, returns = funded({"full": full, "stripped": less, "peers": ref}, y, sy, [("full", "stripped")], True)
    original = json.loads(pilot.RESULT.read_bytes())["results"]["pkg6_sectors"]["gap"]
    summary["full_gap"] = float((returns.full - returns.peers).mean())
    summary["stripped_gap"] = float((returns.stripped - returns.peers).mean())
    summary["changed_months"] = int((full != less).any(axis=1).sum())
    require(abs(summary["full_gap"] - original) < 1e-12, "Pilot mismatch")
    return summary, returns


def innovation(y, market, industry):
    require(len(y) == 252, "Training window")
    design = np.column_stack([np.ones(252), market, industry])
    beta = np.linalg.lstsq(design[:189], y[:189], rcond=None)[0]
    residual = y - design @ beta
    return residual[189:].sum() / residual[:189].std(ddof=3)


def rotations(c, mapping):
    names = sorted(mapping)
    funds = sorted(set(mapping.values()))
    columns = names + funds
    groups = {f: [s for s in names if mapping[s] == f] for f in funds}
    first = np.flatnonzero(~c.index.to_period("M").duplicated())
    start = first[(first > 0) & (c.index[first - 1].year >= 2016)]
    dates = c.index[start[:-1] - 1]
    y = pd.DataFrame(c.values[start[1:]] / c.values[start[:-1]] - 1, index=dates, columns=c.columns)
    returns = np.log(c).diff().to_numpy()
    idx = {s: i for i, s in enumerate(c)}
    weights = {
        k: pd.DataFrame(0.0, index=dates, columns=columns)
        for k in ("all", "raw", "residual", "cap_raw", "cap_residual", "etfs", "leaders", "picks", "members")
    }
    for row, i in enumerate(start[:-1]):
        hist = returns[i - 252 : i]
        scores = {s: innovation(hist[:, idx[s]], hist[:, idx["SPY"]], hist[:, idx[mapping[s]]]) for s in names}
        raw = (c.iloc[i - 1] / c.iloc[i - 64]).to_dict()
        end = first[np.searchsorted(first, i) - 11] - 1
        rank = (c.iloc[i - 1] / c.iloc[end]).to_dict()
        selected = sorted(funds, key=lambda f: -rank[f])[:2]
        for f, g in groups.items():
            index = [idx[s] for s in g]
            weights["all"].iloc[row, [columns.index(s) for s in g]] = 1 / (len(funds) * len(g))
            weights["etfs"].at[dates[row], f] = 1 / len(funds)
            vol = np.expm1(hist[-63:, index]).mean(axis=1).std()
            for key, score in [("raw", raw), ("residual", scores)]:
                best = max(g, key=score.__getitem__)
                weights[key].at[dates[row], best] = 1 / len(funds)
                cap = min(1.0, vol / np.expm1(hist[-63:, idx[best]]).std())
                weights["cap_" + key].at[dates[row], best] = cap / len(funds)
            if f in selected:
                weights["leaders"].at[dates[row], f] = 0.5
                weights["picks"].at[dates[row], max(g, key=raw.__getitem__)] = 0.5
                weights["members"].iloc[row, [columns.index(s) for s in g]] = 0.5 / len(g)
    pairs = [
        ("residual", "raw"),
        ("cap_residual", "cap_raw"),
        ("raw", "all"),
        ("leaders", "etfs"),
        ("picks", "leaders"),
        ("picks", "members"),
    ]
    out, portfolio = funded(weights, y[columns], y.SPY, pairs)
    out["residual_gap"] = float((portfolio.residual - portfolio["all"]).mean())
    return out, portfolio


def main():
    for file, sha in json.loads(price.PLAN.read_text())["source_hashes"].items():
        require(digest(ROOT / file) == sha, "Restore " + file)
    doc = {
        "study": "RS-07-09",
        "plan_sha256": digest(price.PLAN),
        "evaluated_holdout": False,
        "engines": {p.name: digest(p) for p in [Path(__file__), Path(price.__file__)]},
    }
    records = {}
    for name, c, o, v, m in price.panels():
        ledger, pending = price.ledger(c, o, v, m)
        levels, filters, alerts = price.analyze(ledger, c, m)
        records[name] = ledger
        doc[name] = {"levels": levels, "filters": filters, "pending": pending}
        if m:
            for k, row in levels.items():
                t = row["break21"]
                t["decision"] = decision(t, [t], doc["early"]["levels"][k]["break21"]["gap"])
            for k in ("volume", "market", "trend", "industry", "both"):
                t = filters[k]
                t["decision"] = decision(t, [t["yes"], t["no"]], doc["early"]["filters"].get(k, {}).get("gap"))
            doc["other_alerts"] = alerts
            doc["rotation"], records["rotation"] = rotations(c, m)
    doc["ablation"], records["ablation"] = ablate()
    files = {k: f.to_csv(index=k in ("ablation", "rotation"), float_format="%.12g") for k, f in records.items()}
    doc["audits"] = {k: hashlib.sha256(v.encode()).hexdigest() for k, v in files.items()}
    serialized = json.dumps(doc, allow_nan=False, indent=2) + "\n"
    if RESULT.exists():
        require(RESULT.read_text() == serialized, "RS-07-09 changed")
        print("Exact batch replay")
    else:
        with RESULT.open("x") as out:
            out.write(serialized)
    price.AUDIT.mkdir(exist_ok=True)
    for k, txt in files.items():
        (price.AUDIT / (k + ".csv")).write_text(txt)
        print(k, len(records[k]))


if __name__ == "__main__":
    main()
