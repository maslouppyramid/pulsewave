"""MOM-01. Run from repository root with python -m backend.research.momentum_study."""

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

ROOT = shared.ROOT
PLAN = shared.REGISTRY / "MOM-01-v1.plan.json"
RESULT = shared.REGISTRY / "MOM-01-v1.result.json"
STATES = ("positive", "nonpositive")


def inputs():
    p = json.loads(PLAN.read_bytes())
    if (
        p["plan_id"] != shared.fingerprint({k: v for k, v in p.items() if k != "plan_id"})
        or shared.sha((ROOT / p["spec"]).read_bytes()) != p["spec_sha256"]
        or shared.sha(Path(shared.__file__).read_bytes()) != p["helper_sha256"]
    ):
        raise ValueError("Registered input changed")
    if p["environment"] != {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "exchange_calendars": xc.__version__,
    }:
        raise ValueError("Restore registered environment")
    return p


def complete_months(bars, calendar):
    """Reject internal gaps and partial first months. Trim an unfinished final month."""
    shared.check_prices(bars, calendar[calendar <= bars.index[-1]])
    if calendar[-1].to_period("M") != bars.index[-1].to_period("M"):
        raise ValueError("Provide the exchange calendar through the last archive month")
    x = (
        bars.assign(date=bars.index)
        .groupby(bars.index.to_period("M"))
        .agg(
            entry=("date", "first"), endpoint=("date", "last"), opening=("adjOpen", "first"), close=("adjClose", "last")
        )
    )
    if bars.index[-1] < calendar[-1]:
        x = x.iloc[:-1]
    if not x.index.equals(pd.period_range(x.index[0], x.index[-1], freq="M")):
        raise ValueError("Missing month")
    return x


def paired(months):
    # Index by outcome month. The signal uses the two prior month ends exactly one year apart.
    f = months[["entry", "endpoint"]].copy()
    f["origin"] = months.endpoint.shift(1)
    f["reference"] = months.endpoint.shift(13)
    f["state"] = np.where(months.close.shift(1) > months.close.shift(13), *STATES)
    f["up"] = (months.close > months.opening).astype(int)
    f = f.iloc[13:].copy()
    f.index.name = "outcome_month"
    if (
        f.empty
        or not (f.origin < f.entry).all()
        or not (f.entry <= f.endpoint).all()
        or not f.origin.iloc[1:].reset_index(drop=True).equals(f.endpoint.iloc[:-1].reset_index(drop=True))
    ):
        raise ValueError("Calendar pairing error")
    return f


def forecasts(f, p):
    """Shift cumulative totals by one outcome before estimating either probability."""
    g = f.copy()
    g["training_n"] = np.arange(len(g))
    g["baseline"] = g.up.cumsum().shift(1) / g.training_n
    for state in STATES:
        member = g.state.eq(state)
        count = member.cumsum().shift(1, fill_value=0)
        g["training_" + state] = count
        g["rate_" + state] = (g.up * member).cumsum().shift(1) / count.where(count > 0)
    g["supported"] = g[["training_" + s for s in STATES]].min(axis=1) >= p["min_training_per_state"]
    g["forecast"] = np.where(g.state == STATES[0], g.rate_positive, g.rate_nonpositive)
    g.loc[~g.supported, "forecast"] = g.baseline
    for k in ("forecast", "baseline"):
        g[k + "_error"] = (g[k] - g.up) ** 2
    return g.iloc[p["training_pairs"] :].copy()


def errors(g):
    a, b = float(g.forecast_error.mean()), float(g.baseline_error.mean())
    return {"forecast_error": a, "baseline_error": b, "skill": 1 - a / b if b else None}


def group_summary(g):
    return {
        "n": len(g),
        "up": int(g.up.sum()),
        "non_up": int((g.up == 0).sum()),
        **{
            k: float(g[v].mean()) if len(g) else None
            for k, v in [("observed", "up"), ("forecast", "forecast"), ("baseline", "baseline")]
        },
    }


def summarize(g):
    groups = {s: group_summary(g[g.state.eq(s)]) for s in STATES}
    a, b = [groups[s]["observed"] for s in STATES]
    calls = {
        "indicator": g.forecast,
        "baseline": g.baseline,
        "always_up": np.ones(len(g)),
        "literal_sign": g.state.eq("positive").astype(float),
    }
    return {
        **group_summary(g),
        **errors(g),
        "by_state": groups,
        "spread": a - b if a is not None and b is not None else None,
        "unsupported": int((~g.supported).sum()),
        "classification": {k: shared.classification(g.up, v) for k, v in calls.items()},
    }


def bootstrap(periods, p):
    rng = np.random.Generator(np.random.PCG64(p["seed"]))
    totals = np.zeros((p["resamples"], 2))
    width = p["block_months"]
    for g in periods:
        loss = g[["forecast_error", "baseline_error"]].to_numpy()
        for start in range(0, len(g), width):
            at = rng.integers(len(g), size=(len(totals), 1))
            indices = (at + np.arange(min(width, len(g) - start))) % len(g)
            totals += loss[indices].sum(axis=1)
    a, b = totals[totals[:, 1] > 0].T
    return {"valid": len(b), "ci95": np.quantile(1 - a / b, [0.025, 0.975]).tolist() if len(b) else [None, None]}


def decide(scores, p):
    overall = scores["pooled"]
    folds = list(scores["blocks"].values())
    ci = scores["bootstrap"]
    if (
        overall["unsupported"]
        or not min(overall["up"], overall["non_up"])
        or any(
            overall["by_state"][s]["n"] < p["min_development_per_state"] or scores["runs"][s] < p["min_runs"]
            for s in STATES
        )
        or len(folds) != len(p["blocks"])
        or any(b["skill"] is None for b in folds)
        or ci["valid"] < p["min_valid"]
    ):
        return "INCONCLUSIVE"
    lo, hi = ci["ci95"]
    if (
        overall["skill"] >= p["min_skill"]
        and overall["spread"] > 0
        and lo > 0
        and sum(b["skill"] > 0 for b in folds) >= p["min_positive_blocks"]
    ):
        return "PROMISING"
    return "REJECTED_FOR_MINIMUM" if hi < p["min_skill"] else "INCONCLUSIVE"


def evaluate(bars, p):
    sessions = xc.get_calendar(p["calendar"], start="2006-01-01", end="2026-12-31").sessions
    f = paired(complete_months(bars, sessions))
    if not f.index.equals(pd.period_range("2007-02", "2026-11", freq="M")):
        raise ValueError("Unexpected outcomes")
    g = forecasts(f, p)
    blocks = {str(a): g.loc[str(a) : str(b)] for a, b in p["blocks"]}
    if (
        not g.index.equals(pd.period_range("2013-01", "2026-11", freq="M"))
        or [len(z) for z in blocks.values()] != p["expected_origins"]
        or not pd.concat(blocks.values()).equals(g)
        or g[["baseline", "forecast", "forecast_error", "baseline_error"]].isna().any().any()
    ):
        raise ValueError("Incomplete paired coverage")
    starts = g.state[g.state.ne(g.state.shift())]
    scores = {
        "pooled": summarize(g),
        "blocks": {k: summarize(z) for k, z in blocks.items()},
        "runs": {s: int(starts.eq(s).sum()) for s in STATES},
        "bootstrap": bootstrap(blocks.values(), p),
        "leave_year_out": {str(year): errors(g[g.index.year != year]) for year in g.index.year.unique()},
    }
    return scores, g


def main():
    p = inputs()
    source = Path(__file__).resolve()
    files = [source, PLAN, ROOT / p["spec"]]
    rev = subprocess.check_output(["git", "log", "-1", "--format=%H", "--", *files], cwd=ROOT, text=True).strip()
    for path in files:
        if (
            not rev
            or subprocess.check_output(["git", "show", rev + ":" + path.relative_to(ROOT).as_posix()], cwd=ROOT)
            != path.read_bytes()
        ):
            raise ValueError("Commit frozen files before scoring")
    identity = {"plan_id": p["plan_id"], "code_revision": rev, "engine_sha256": shared.sha(source.read_bytes())}
    run_id = shared.fingerprint(identity)
    if RESULT.exists():
        saved = json.loads(RESULT.read_bytes())
        if saved["run_id"] != run_id:
            raise ValueError("Preserve registered trial and version new study")
        print("Reusing", run_id, saved["verdict"])
        return
    bars = shared.load_spy(p)
    private = shared.CACHE / "momentum"
    private.mkdir(exist_ok=True)
    with (private / (p["plan_id"] + ".run.json")).open("x") as marker:
        json.dump({"run_id": run_id, **identity}, marker)
    scores, audit = evaluate(bars, p)
    verdict = decide(scores, p)
    csv = audit.to_csv(date_format="%Y-%m-%d").encode()
    with (private / (run_id + ".csv.gz")).open("xb") as out:
        out.write(gzip.compress(csv, mtime=0))
    result = {
        "study": p["study"],
        "run_id": run_id,
        **identity,
        "audit_sha256": shared.sha(csv),
        "verdict": verdict,
        "evaluated_holdout": False,
        "primary_horizon": p["primary_horizon"],
        "scores": scores,
    }
    with RESULT.open("x") as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write("\n")
    print(run_id, verdict)


if __name__ == "__main__":
    main()
