"""Frozen standalone development screens. Outputs contain aggregates only."""

import argparse
import json
import subprocess
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

from . import macro_batch_data as data

SETTINGS = {
    "BREADTH": ([1980, 1992, 2004, 2016], 63, 1),
    "FCI": ([2017, 2019, 2022, 2024], 2, -1),
    "ORDERS": ([2017, 2019, 2022, 2024], 6, 1),
    "INFL": ([2006, 2011, 2016, 2021], 6, 1),
    "BOND": ([2013, 2017, 2021, 2024], 126, 1),
    "POLICY": ([2023, 2024, 2025, 2026], 4, -1),
    "HY": (["2024-01", "2025-01", "2025-07", "2026-01"], 3, 1),
    "VALUE": ([1920, 1945, 1970, 1995], 120, -1),
    "PUT": ([2015, 2016, 2017, 2018], 21, -1),
    "COT": ([2014, 2017, 2020, 2023], 13, 1),
    "BREAK": ([2013, 2017, 2021, 2024], 63, 1),
    "STRUCT": ([2013, 2017, 2021, 2024], 63, 1),
    "REV": ([2013, 2017, 2021, 2024], 21, -1),
}
LEVEL = {"FCI", "ORDERS", "INFL", "BOND", "VALUE"}
EXPLORE = {"COT", "PUT", "HY", "VALUE", "BREADTH", "POLICY"}
RESULT = data.REG / "MACRO-BATCH-v1.result.json"


def states(k, tr, te):
    if k in {"BREAK", "REV", "STRUCT", "HY", "BREADTH"}:
        edges = [0.5]
    elif k == "POLICY":
        edges = [0.25, 0.5, 0.75]
    else:
        groups = {"BOND": 5, "VALUE": 3}.get(k, 2)
        edges = np.quantile(tr.x, np.arange(1, groups) / groups)
    return np.searchsorted(edges, tr.x), np.searchsorted(edges, te.x)


def forecast(k, t):
    starts = [pd.Timestamp(str(y)) for y in SETTINGS[k][0]]
    pool = t.loc[(t.index >= starts[0]) & t.x.notna()]
    out = []
    dynamic = k in {"HY", "POLICY"}
    for time, te in pool.groupby(pool.index if dynamic else pool.index.year):
        cutoff = time if dynamic else pd.Timestamp(year=time, month=1, day=1)
        tr = t.loc[t.end < cutoff]
        if k == "HY" and len(tr) < 8:
            continue
        assert len(tr) > 0 and tr.index.max() < cutoff
        func = np.median if k in LEVEL else np.mean
        uncond = func(tr.y)
        a, b = states(k, tr, te)
        te = te.copy()
        te["group"] = b
        te["fit_n"] = len(tr)
        te["uncond"] = uncond
        te["fallback"] = False
        te["base"] = te.base.fillna(uncond)
        te["fit_end"] = tr.end.max()
        te["pred"] = uncond
        if k in {"POLICY", "INFL"}:
            te["pred"] = te.x
        else:
            for label in np.unique(b):
                sub = tr.loc[a == label]
                mask = te.group == label
                ok = len(sub) >= (2 if k == "HY" else 5)
                te.loc[mask, "fallback"] = not ok
                te.loc[mask, "pred"] = func(sub.y) if ok else uncond
                if k == "HY":
                    te.loc[mask, "pred_bp"] = np.median(sub.bp if ok else tr.bp)
        out.append(te)
    o = pd.concat(out)
    o["period"] = np.searchsorted(starts, o.index, side="right") - 1
    for name in ["base", "pred", "uncond"]:
        o[name + "_loss"] = (o.y - o[name]).abs() ** (1 if k in LEVEL else 2)
    assert np.isfinite(o[["pred_loss", "base_loss"]]).all().all()
    assert (o.fit_end < o.index).all()
    return o


def bootstrap(o, length, seed):
    """Sum adjacent paired errors with random circular starts, within periods."""
    rng = np.random.default_rng(seed)
    totals = np.zeros((5000, 2))
    for _, group in o.groupby("period"):
        a = group[["pred_loss", "base_loss"]].to_numpy()
        n = len(a)
        m = min(length, n)
        prefix = np.vstack(([0.0, 0.0], np.tile(a, (2, 1)).cumsum(axis=0)))
        i = rng.integers(n, size=(len(totals), (n + m - 1) // m))
        sizes = np.minimum(m, n - np.arange(0, n, m))
        totals += (prefix[i + sizes] - prefix[i]).sum(axis=1)
    valid = totals[:, 1] > 0
    if not valid.any():
        return None, None, 0
    skill = 1 - totals[valid, 0] / totals[valid, 1]
    return *(np.quantile(skill, [q, 1 - q]).tolist() for q in [0.025, 0.025 / 13]), int(valid.sum())


def disjoint(o):
    last = pd.Timestamp.min
    use = []
    for date, end in o.end.items():
        if date > last:
            use.append(date)
            last = end
    return o.loc[use]


def summary(o):
    a, b = o.pred_loss.mean(), o.base_loss.mean()
    return {
        "n": len(o),
        "start": str(o.index[0].date()),
        "last": str(o.index[-1].date()),
        "error": float(a),
        "baseline": float(b),
        "skill": float(1 - a / b) if b > 0 else None,
    }


def runs(mask):
    return int((mask & ~mask.shift(fill_value=False)).sum())


def score(k, o, seed):
    _, block, sign = SETTINGS[k]
    ci, wide, valid = bootstrap(o, block, seed)
    periods = [summary(g) for _, g in o.groupby("period")]
    primary = summary(o)
    separate = summary(disjoint(o))
    func = np.median if k in LEVEL else np.mean
    groups = [
        {
            "state": int(label),
            "n": len(g),
            "periods": int(g.period.nunique()),
            "forecast": float(func(g.pred)),
            "actual": float(func(g.y)),
            "base": float(func(g.base)),
        }
        for label, g in o.groupby("group")
    ]
    positive = sum(p["skill"] is not None and p["skill"] > 0 for p in periods)
    direction = (groups[-1]["actual"] - groups[0]["actual"]) * sign > 0
    issues = []
    if len(periods) != 4:
        issues.append("missing period")
    if separate["n"] < 30:
        issues.append("fewer than 30 disjoint outcomes")
    if len(o) < block * 12:
        issues.append("fewer than 12 block lengths")
    if valid < 4950 or primary["skill"] is None:
        issues.append("undefined benchmark")
    if len(groups) < 2 or any(g["n"] < 20 or g["periods"] < 3 for g in groups):
        issues.append("sparse states")
    if o.fallback.mean() >= 0.10:
        issues.append("fallback frequency")
    if k not in LEVEL and min(o.y.sum(), len(o) - o.y.sum()) < 10:
        issues.append("sparse outcome")
    extra = {"unconditional_error": float(o.uncond_loss.mean())}
    if k not in LEVEL:
        extra.update(
            positive_labels=int(o.y.sum()),
            positive_runs=runs(o.y.eq(1)),
            rate=float(o.y.mean()),
            predicted_rate=float(o.pred.mean()),
        )
    if k == "BREAK":
        extra["breakout_runs"] = runs(o.x.eq(1))
    if k == "BOND":
        extra["unchanged_error"] = float((o.y - o.x).abs().mean())
    if k == "HY":
        extra.update(
            median_change_error_bp=float((o.bp - o.pred_bp).abs().mean()), zero_change_error_bp=float(o.bp.abs().mean())
        )
    if k == "POLICY":
        extra["cut_runs"] = runs(o.y.eq(1))
    if k == "BREADTH":
        extra["groups_required"] = 49
    if k in EXPLORE:
        verdict = "EXPLORATORY"
    elif issues:
        verdict = "INCONCLUSIVE"
    elif wide[1] < 0.01:
        verdict = "REJECTED_FOR_MINIMUM"
    elif (
        primary["skill"] >= 0.01
        and wide[0] > 0
        and positive >= 3
        and separate["skill"] is not None
        and separate["skill"] > 0
        and direction
        and (k not in {"ORDERS", "FCI"} or primary["error"] < extra["unconditional_error"])
    ):
        verdict = "PROMISING"
    else:
        verdict = "INCONCLUSIVE"
    return {
        "primary": primary,
        "verdict": verdict,
        "metric": "MAE" if k in LEVEL else "Brier",
        "ci95": ci,
        "adjusted": wide,
        "valid_draws": valid,
        "periods": periods,
        "improved": positive,
        "groups": groups,
        "disjoint": separate,
        "fallbacks": int(o.fallback.sum()),
        "direction_agrees": direction,
        "support_issues": issues,
        "largest_miss": str(o.pred_loss.idxmax().date()),
        "diagnostics": extra,
    }


def run(fetch=False, replay=False):
    plan = data.check_sources(fetch)
    assert data.digest(data.ROOT / "docs" / plan["spec"]) == plan["spec_sha256"]
    plan_id = data.digest(data.PLAN)
    hashes = {f.name: data.digest(f) for f in [Path(__file__), Path(data.__file__)]}
    identity = sha256((plan_id + json.dumps(hashes, sort_keys=True)).encode()).hexdigest()
    prior = json.loads(RESULT.read_text()) if RESULT.exists() else None
    if prior:
        if prior["batch_id"] != identity:
            raise ValueError("Source or code changed. Use a new trial.")
        if not replay:
            print("Reusing", identity)
            return prior
    else:
        rows = [json.loads(r) for r in (data.REG / "ledger.jsonl").read_text().splitlines()]
        assert not {r["study"] for r in rows}.intersection(t["id"] for t in plan["trials"])
    tables = data.prepare()
    results = {}
    for trial in plan["trials"]:
        key = trial["id"]
        k = key.split("-")[0]
        out = forecast(k, tables[k])
        out.to_csv(data.DATA / (k + "-audit.csv"))
        item = score(k, out, trial["seed"])
        item["run_id"] = sha256((identity + key).encode()).hexdigest()
        item["complete_rows"] = len(tables[k])
        for name, t in tables.items():
            if name.startswith(k + "_"):
                item["sensitivity"] = {name: summary(forecast(k, t))}
        results[key] = item
        print(key, item["verdict"], item["primary"], item["adjusted"], flush=True)
    if prior:
        assert prior["results"] == results
        print("Exact replay", identity)
        return prior
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=data.ROOT, text=True).strip()
    batch = {
        "batch_id": identity,
        "plan_id": plan_id,
        "code_revision": revision,
        "hashes": hashes,
        "evaluated_holdout": False,
        "results": results,
    }
    with RESULT.open("x") as f:
        json.dump(batch, f, indent=2, allow_nan=False)
        f.write("\n")
    return batch


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--replay", action="store_true")
    run(**vars(parser.parse_args()))
