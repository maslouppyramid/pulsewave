"""IV-01. Run python -m backend.research.iv_study from the repository root."""

from __future__ import annotations

import gzip
import json
import platform
import subprocess
from pathlib import Path

import exchange_calendars as xc
import numpy as np
import pandas as pd

from . import direction_study as shared
from . import iv_data as data

H = pd.Timedelta(days=30)
MODELS = ("calibrated", "trailing", "raw", "historical", "scaled_trailing", "lagged")
ROOT = shared.ROOT


def plan():
    p = json.loads(data.PLAN.read_bytes())
    if p["plan_id"] != shared.fingerprint({k: v for k, v in p.items() if k != "plan_id"}) or any(
        shared.sha(path.read_bytes()) != p[key + "_sha256"]
        for key, path in [
            ("helper", Path(shared.__file__)),
            ("normalizer", Path(data.__file__)),
            ("spec", ROOT / p["spec"]),
        ]
    ):
        raise ValueError("Registered protocol changed")
    if p["environment"] != {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "exchange_calendars": xc.__version__,
    }:
        raise ValueError("Use registered environment")
    return p


def observations(prices, exclude=None):
    dates = prices.index
    # Anchor each window at the last price on or before its left boundary.
    first = dates.searchsorted(dates - H, side="right") - 1
    last = dates.searchsorted(dates + H, side="right") - 1
    t = np.arange(len(dates))
    keep = (first >= 0) & (dates + H <= dates[-1])
    if exclude is not None:
        j = dates.get_loc(exclude)
        keep &= (first > j) | (last < j)
    i = t[keep]
    left, right = first[i], last[i]
    if np.any(i - left < 15) or np.any(right - i < 15):
        raise ValueError("Too few returns in calendar window")
    squared = np.diff(np.log(prices.SPX.to_numpy())) ** 2
    sums = np.r_[0.0, np.cumsum(squared)]

    def vol(a, b):
        return 100 * np.sqrt((365 / 30) * (sums[b] - sums[a]))

    f = pd.DataFrame(
        {
            "trailing_start": dates[left],
            "target_last": dates[right],
            "maturity": dates[i] + H,
            "trailing_n": i - left,
            "forward_n": right - i,
            "trailing": vol(left, i),
            "actual": vol(i, right),
            "raw": prices.VIX.to_numpy()[i],
            "previous": prices.VIX.to_numpy()[i - 1],
        },
        index=dates[i],
    )
    if not np.isfinite(f[["trailing", "actual", "raw", "previous"]]).all().all() or (f.trailing <= 0).any():
        raise ValueError("Invalid volatility")
    return f


def fit_predict(obs, start, end):
    training = obs[obs.maturity < pd.Timestamp(start)]
    g = obs[(obs.index >= pd.Timestamp(start)) & (obs.maturity <= pd.Timestamp(end))].copy()
    if training.empty or g.empty or training.maturity.max() >= g.index.min():
        raise ValueError("Unsupported training or forecast range")
    g["period"] = start[:4]
    g["training_n"] = len(training)
    g["training_maturity"] = training.maturity.max()
    for dest, src in [("calibrated", "raw"), ("scaled_trailing", "trailing"), ("lagged", "previous")]:
        factor = (training.actual / training[src]).median()
        g[dest + "_factor"] = factor
        g[dest] = factor * g[src]
    g["historical"] = training.actual.median()
    for k in MODELS:
        g[k + "_loss"] = (g[k] - g.actual).abs()
    return g


def separated(g):
    indices = []
    for t in g.index:
        if not indices or t >= indices[-1] + H:
            indices.append(t)
    return g.loc[indices]


def summarize(g):
    if g.empty:
        return {"n": 0}
    base = float(g.trailing_loss.mean())
    result = {"n": len(g), "actual": float(g.actual.mean())}
    for k in MODELS:
        mae = float(g[k + "_loss"].mean())
        result[k] = {
            "mean": float(g[k].mean()),
            "mae": mae,
            "bias": float((g[k] - g.actual).mean()),
            "over": float((g[k] > g.actual).mean()),
            "skill": 1 - mae / base if base else None,
        }
    return result


def bootstrap(periods, p):
    rng = np.random.Generator(np.random.PCG64(p["seed"]))
    loss = np.zeros((p["resamples"], 2))
    for g in periods:
        values = g[["calibrated_loss", "trailing_loss"]].to_numpy()
        n = len(g)
        sums = np.vstack([np.zeros(2), np.tile(values, (2, 1)).cumsum(axis=0)])
        for k in range(0, n, p["segment"]):
            i = rng.integers(n, size=len(loss))
            loss += sums[i + min(p["segment"], n - k)] - sums[i]
    a, b = loss[loss[:, 1] > 0].T
    return {"valid": len(b), "ci95": np.quantile(1 - a / b, [0.025, 0.975]).tolist() if len(b) else [None, None]}


def evaluate(prices, p):
    obs = observations(prices)
    groups = [fit_predict(obs, a, b) for a, b in p["blocks"]]
    disjoint = [separated(g) for g in groups]
    if list(map(len, groups)) != p["expected_origins"] or list(map(len, disjoint)) != p["expected_disjoint"]:
        raise ValueError("Check registered calendar counts")
    joined = pd.concat(groups)
    if not joined.index.is_unique or joined.isna().any().any():
        raise ValueError("Incomplete or duplicate origins")
    folds = {}
    for g in groups:
        first = g.iloc[0]
        folds[first.period] = {
            **summarize(g),
            "training_n": int(first.training_n),
            "training_maturity": str(first.training_maturity.date()),
            "factor": float(first.calibrated_factor),
        }
    bands = pd.cut(joined.raw, [0, 15, 20, 30, np.inf], right=False, labels=["under15", "15to20", "20to30", "30plus"])
    cleaned = observations(prices, pd.Timestamp("2019-02-28"))
    sensitivity = pd.concat([fit_predict(cleaned, a, b) for a, b in p["blocks"]])
    return {
        "pooled": summarize(joined),
        "blocks": folds,
        "disjoint": summarize(pd.concat(disjoint)),
        "bootstrap": bootstrap(groups, p),
        "bands": {k: summarize(joined[bands == k]) for k in bands.cat.categories},
        "excluding_disputed_close": summarize(sensitivity),
        "leave_year_out": {
            str(y): summarize(joined[joined.index.year != y])["calibrated"]["skill"] for y in joined.index.year.unique()
        },
    }, joined


def decide(scores, p):
    ci = scores["bootstrap"]
    folds = list(scores["blocks"].values())
    if (
        len(folds) != len(p["blocks"])
        or any(g["training_n"] < p["min_train"] or not g["trailing"]["mae"] for g in folds)
        or scores["disjoint"]["n"] < p["min_disjoint"]
        or scores["bands"]["30plus"]["n"] < p["min_high"]
        or ci["valid"] < p["min_valid"]
    ):
        return "INCONCLUSIVE"
    lo, hi = ci["ci95"]
    if (
        scores["pooled"]["calibrated"]["skill"] >= p["min_skill"]
        and lo > 0
        and sum(g["calibrated"]["skill"] > 0 for g in folds) >= p["min_positive_blocks"]
    ):
        return "PROMISING"
    return "REJECTED_FOR_MINIMUM" if hi < p["min_skill"] else "INCONCLUSIVE"


def main():
    p = plan()
    source = Path(__file__).resolve()
    files = [source, data.PLAN, ROOT / p["spec"], Path(data.__file__)]
    rev = subprocess.check_output(["git", "log", "-1", "--format=%H", "--", *files], cwd=ROOT, text=True).strip()
    for path in files:
        if (
            not rev
            or subprocess.check_output(["git", "show", rev + ":" + path.relative_to(ROOT).as_posix()], cwd=ROOT)
            != path.read_bytes()
        ):
            raise ValueError("Commit registered files before scoring")
    identity = {"plan_id": p["plan_id"], "code_revision": rev, "engine_sha256": shared.sha(source.read_bytes())}
    run_id = shared.fingerprint(identity)
    if data.RESULT.exists():
        saved = json.loads(data.RESULT.read_bytes())
        if saved["run_id"] != run_id:
            raise ValueError("Preserve original result and version any new study")
        print("Reusing", run_id, saved["verdict"])
        return
    prices = data.load()
    if len(prices) != p["sessions"] or data.identity(prices) != p["normalized_sha256"]:
        raise ValueError("Restore the frozen Cboe snapshot")
    with (data.CACHE / (p["plan_id"] + ".run.json")).open("x") as out:
        json.dump({"run_id": run_id, **identity}, out)
    scores, audit = evaluate(prices, p)
    raw = audit.to_csv(date_format="%Y-%m-%d").encode()
    with (data.CACHE / (run_id + ".csv.gz")).open("xb") as out:
        out.write(gzip.compress(raw, mtime=0))
    result = {
        "study": p["study"],
        "run_id": run_id,
        **identity,
        "audit_sha256": shared.sha(raw),
        "evaluated_holdout": False,
        "primary_horizon": p["primary_horizon"],
        "verdict": decide(scores, p),
        "scores": scores,
    }
    with data.RESULT.open("x") as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write("\n")
    print(run_id, result["verdict"])


if __name__ == "__main__":
    main()
