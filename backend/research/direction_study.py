"""Standalone DIR-SPY-001. Run from the repository root with python -m backend.research.direction_study."""

from __future__ import annotations

import gzip
import hashlib
import json
import platform
import subprocess
from pathlib import Path

import exchange_calendars as xc
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "backend/research/registry/market"
PLAN = REGISTRY / "DIR-SPY-001-v1.plan.json"
CACHE = ROOT / "backend/.cache"
SOURCE = CACHE / "hist20y/SPY.json"
METRICS = ("direction", "signed", "absolute")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fingerprint(data: dict) -> str:
    return sha(json.dumps(data, sort_keys=True, separators=(",", ":")).encode())


def plan():
    p = json.loads(PLAN.read_bytes())
    if p["plan_id"] != fingerprint({k: v for k, v in p.items() if k != "plan_id"}):
        raise ValueError("Frozen plan changed")
    if p["spec_sha256"] != sha((ROOT / p["spec"]).read_bytes()):
        raise ValueError("Specification changed")
    if p["environment"] != {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "exchange_calendars": xc.__version__,
    }:
        raise ValueError("Restore the registered environment to reproduce this run")
    return p


def check_prices(bars, sessions):
    if not bars.index.equals(sessions):
        raise ValueError("Unexpected, duplicate, unordered or missing sessions")
    if not (np.isfinite(bars.values).all() and (bars.values > 0).all()):
        raise ValueError("Invalid adjusted prices")


def load_spy(p):
    calendar = xc.get_calendar(p["calendar"], start=p["first"], end=p["last"]).sessions
    if len(calendar) != p["sessions"] or sha("\n".join(calendar.strftime("%Y-%m-%d")).encode()) != p["calendar_sha256"]:
        raise ValueError("Calendar mismatch")
    raw = SOURCE.read_bytes()
    if sha(raw) != p["input_sha256"]:
        raise ValueError("SPY snapshot mismatch")
    rows = pd.DataFrame(json.loads(raw))
    bars = rows[["adjOpen", "adjClose"]].astype(float)
    bars.index = pd.DatetimeIndex(rows.date.str[:10]).as_unit(calendar.unit)
    check_prices(bars, calendar)
    return bars


def states(close, lookback):
    ma = close.rolling(lookback).mean()
    return pd.Series(np.where(close >= ma, "A", "B"), index=close.index).where(ma.notna())


def outcomes(bars, h):
    # The origin close is observed. Exposure starts at the following session's open.
    r = 100 * (bars.adjClose.shift(-h) / bars.adjOpen.shift(-1) - 1)
    return pd.DataFrame({"direction": (r > 0).astype(float).where(r.notna()), "signed": r, "absolute": r.abs()})


def estimate(training):
    return {
        "direction": training.direction.mean(),
        "signed": training.signed.median(),
        "absolute": training.absolute.median(),
    }


def fit(training, minimum):
    counts = {k: int((training.state == k).sum()) for k in ("A", "B")}
    supported = min(counts.values()) >= minimum
    base = estimate(training)
    models = {k: estimate(training[training.state == k]) if supported else base for k in counts}
    return counts, supported, base, models


def errors(actual, predicted, key):
    delta = abs(actual - predicted)
    return delta**2 if key == "direction" else delta


def forecasts(bars, p, h):
    """Fit once per period from only the preceding prefix. Purge every unmatured label."""
    periods = []
    labels = states(bars.adjClose, p["lookback"])
    for first, last in p["blocks"]:
        past = bars[bars.index.year < first]
        block = bars.loc[str(first) : str(last)]
        train = outcomes(past, h).assign(state=labels).iloc[p["lookback"] - 1 : -h]
        if train.empty or train.isna().any().any() or len(train) != len(past) - p["lookback"] + 1 - h:
            raise ValueError("Training coverage mismatch")
        counts, supported, base, models = fit(train, p["min_training_per_state"])
        f = pd.DataFrame(index=block.index[:-h])
        f.index.name = "origin"
        f["horizon"] = h
        f["block"] = first
        f["training_end"] = past.index[-1]
        f["training_last_origin"] = train.index[-1]
        f["training_A"] = counts["A"]
        f["training_B"] = counts["B"]
        f["supported"] = supported
        f["state"] = labels.reindex(f.index)
        f["entry"] = block.index[1 : len(block) - h + 1]
        f["endpoint"] = block.index[h:]
        for key in METRICS:
            f[key + "_baseline"] = base[key]
            f[key + "_forecast"] = f.state.map({k: m[key] for k, m in models.items()})
        actual = outcomes(block, h)
        for key in METRICS:
            f[key] = actual[key]
            for method in ("baseline", "forecast"):
                f[key + "_" + method + "_error"] = errors(f[key], f[key + "_" + method], key)
        if (
            f.empty
            or f.isna().any().any()
            or f.endpoint.max() != block.index[-1]
            or f.training_end.max() >= f.index.min()
        ):
            raise ValueError("Forecast boundary or pairing error")
        periods.append(f)
    return periods


def classification(y, predicted):
    up = y == 1
    signal = predicted > 0.5
    tp = int((up & signal).sum())
    tn = int((~up & ~signal).sum())
    fp = int((~up & signal).sum())
    fn = int((up & ~signal).sum())
    return {
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "accuracy": (tp + tn) / len(y),
        "balanced_accuracy": (tp / (tp + fn) + tn / (tn + fp)) / 2 if (tp + fn) * (tn + fp) else None,
    }


def metric(frame, key):
    baseline = float(frame[key + "_baseline_error"].mean())
    candidate = float(frame[key + "_forecast_error"].mean())
    return {
        "baseline_error": baseline,
        "forecast_error": candidate,
        "skill": 1 - candidate / baseline if baseline > 0 else None,
    }


def summary(frame):
    if frame.empty:
        return {"n": 0}
    y = frame.direction
    out = {
        "n": len(frame),
        "up": int(y.sum()),
        "non_up": int((y == 0).sum()),
        "observed_up_rate": y.mean(),
        "mean_probability": frame.direction_forecast.mean(),
        "baseline_probability": frame.direction_baseline.mean(),
        "probability_difference": (frame.direction_forecast - frame.direction_baseline).mean(),
        "classification": {
            "indicator": classification(y, frame.direction_forecast),
            "baseline": classification(y, frame.direction_baseline),
            "always_up": classification(y, np.ones(len(y))),
        },
    }
    for key in METRICS:
        out[key] = metric(frame, key)
        if key != "direction":
            out[key].update(
                observed_median=frame[key].median(),
                median_forecast=frame[key + "_forecast"].median(),
                median_baseline=frame[key + "_baseline"].median(),
            )
    return out


def describe(f):
    return {**summary(f), "by_state": {k: summary(f[f.state == k]) for k in ("A", "B")}}


def intervals(frames, h, p):
    """Use circular prefix sums to resample paired loss series without allocating 5,000 full histories."""
    rng = np.random.Generator(np.random.PCG64(p["seed"]))
    count = p["resamples"]
    totals = np.zeros((count, len(METRICS), 2))
    segment = max(p["min_block_length"], h)
    for f in frames:
        n = len(f)
        loss = (
            f[[k + "_" + m + "_error" for k in METRICS for m in ("forecast", "baseline")]]
            .to_numpy()
            .reshape(n, len(METRICS), 2)
        )
        length = min(n, segment)
        prefix = np.concatenate((np.zeros((1, len(METRICS), 2)), np.tile(loss, (2, 1, 1)).cumsum(axis=0)))
        for offset in range(0, n, length):
            starts = rng.integers(n, size=count)
            totals += prefix[starts + min(length, n - offset)] - prefix[starts]
    result = {}
    for i, key in enumerate(METRICS):
        c, b = totals[:, i].T
        valid = b > 0
        values = 1 - c[valid] / b[valid]
        result[key] = {
            "invalid": int((~valid).sum()),
            "length": segment,
            "ci95": np.quantile(values, [0.025, 0.975], method="linear").tolist() if len(values) else [None, None],
        }
    return result


def decide(score, p):
    """Apply the frozen primary decision tree in order."""
    folds = score["blocks"].values()
    totals = score["pooled"]
    ci = score["bootstrap"]["direction"]
    k = p["horizons"].index(p["primary_horizon"])
    if (
        len(folds) != len(p["blocks"])
        or any(not f["supported"] or f["direction"]["skill"] is None for f in folds)
        or totals["n"] != p["expected_origins"][k]
        or min(totals["by_state"][s]["n"] for s in ("A", "B")) < p["min_development_per_state"]
        or score["disjoint"]["n"] < p["min_disjoint"]
        or p["resamples"] - ci["invalid"] < p["min_valid"]
    ):
        return "INCONCLUSIVE"
    lo, hi = ci["ci95"]
    positive = sum(f["direction"]["skill"] > 0 for f in folds)
    if totals["direction"]["skill"] >= p["min_skill"] and lo > 0 and positive >= p["min_positive_blocks"]:
        return "PROMISING"
    if hi < p["min_skill"]:
        return "REJECTED_FOR_MINIMUM"
    return "INCONCLUSIVE"


def evaluate(bars, p):
    audit = []
    scores = {}
    for i, h in enumerate(p["horizons"]):
        periods = forecasts(bars, p, h)
        joined = pd.concat(periods)
        separate = pd.concat([f.iloc[::h] for f in periods])
        if len(joined) != p["expected_origins"][i] or len(separate) != p["expected_disjoint"][i]:
            raise ValueError("Unreconciled sample")
        folds = {}
        for f in periods:
            head = f.iloc[0]
            folds[str(head.block)] = {
                **describe(f),
                "supported": bool(head.supported),
                "training_end": str(head.training_end.date()),
                "training_A": int(head.training_A),
                "training_B": int(head.training_B),
            }
        scores[str(h)] = {
            "blocks": folds,
            "pooled": describe(joined),
            "disjoint": describe(separate),
            "bootstrap": intervals(periods, h, p),
        }
        audit.append(joined)
    return scores, pd.concat(audit)


def main():
    p = plan()
    bars = load_spy(p)
    source = Path(__file__).resolve()
    rev = subprocess.check_output(["git", "log", "-1", "--format=%H", "--", str(source)], cwd=ROOT, text=True).strip()
    if (
        not rev
        or subprocess.check_output(["git", "show", rev + ":" + source.relative_to(ROOT).as_posix()], cwd=ROOT)
        != source.read_bytes()
    ):
        raise ValueError("Commit the study engine before evaluation")
    identity = {"plan_id": p["plan_id"], "code_revision": rev, "engine_sha256": sha(source.read_bytes())}
    run_id = fingerprint(identity)
    path = REGISTRY / "DIR-SPY-001-v1.result.json"
    if path.exists():
        existing = json.loads(path.read_bytes())
        if existing["run_id"] != run_id:
            raise ValueError("Registered trial already used. Preserve the result and version any new plan.")
        print("Reusing", path, existing["verdict"])
        return
    private = CACHE / "direction"
    private.mkdir(exist_ok=True)
    with (private / (p["plan_id"] + ".run.json")).open("x") as record:
        json.dump({"run_id": run_id, **identity}, record)
    scores, audit = evaluate(bars, p)
    verdict = decide(scores[str(p["primary_horizon"])], p)
    csv = audit.to_csv(date_format="%Y-%m-%d").encode()
    with (private / (run_id + ".csv.gz")).open("xb") as output:
        output.write(gzip.compress(csv, mtime=0))
    result = {
        "study": p["study"],
        "run_id": run_id,
        **identity,
        "audit_sha256": sha(csv),
        "verdict": verdict,
        "evaluated_holdout": False,
        "primary_horizon": p["primary_horizon"],
        "scores": scores,
    }
    with path.open("x") as output:
        json.dump(result, output, indent=2, allow_nan=False)
        output.write("\n")
    print(path, run_id, verdict)


if __name__ == "__main__":
    main()
