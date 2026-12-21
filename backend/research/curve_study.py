"""Standalone CURVE-01. python -m backend.research.curve_study"""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import platform
import subprocess
from pathlib import Path

import numpy as np
import scipy
from scipy.optimize import minimize
from scipy.special import log_ndtr, ndtr

from . import curve_data as data

ROOT = data.ROOT
REGISTRY = ROOT / "backend/research/registry/market"
PLAN = REGISTRY / "CURVE-01-v1.plan.json"
RESULT = REGISTRY / "CURVE-01-v1.result.json"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fingerprint(obj):
    return sha(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode())


def plan():
    p = json.loads(PLAN.read_bytes())
    if p["plan_id"] != fingerprint({k: v for k, v in p.items() if k != "plan_id"}) or (
        sha((ROOT / p["spec"]).read_bytes()) != p["spec_sha256"]
        or sha(Path(data.__file__).read_bytes()) != p["normalizer_sha256"]
    ):
        raise ValueError("Registration changed")
    if p["environment"] != {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__}:
        raise ValueError("Restore registered environment")
    return p


def months(start, end):
    return np.arange(np.datetime64(start, "M"), np.datetime64(end, "M") + np.timedelta64(1, "M")).astype(str).tolist()


def target(m):
    return f"{int(m[:4]) + 1}-{m[5:]}"


def recession(m, turns):
    # At a known peak the economy is still expanding. A trough is the last recession month.
    return sum(t["turn"] < m for t in turns) % 2


def settled(origin, turns):
    released = [t for t in turns if t["announced"] is None or t["announced"][:7] <= origin]
    return released[-1]["turn"], released


def fit(x, y):
    if set(y) != {0, 1}:
        raise ValueError("Both outcomes required")
    design = np.column_stack((np.ones(len(x)), x))
    signed = design * (2 * np.asarray(y) - 1)[:, None]

    def loss(beta):
        z = signed @ beta
        lp = log_ndtr(z)
        ratio = np.exp(-0.5 * z * z - 0.5 * np.log(2 * np.pi) - lp)
        return -lp.mean(), -signed.T @ ratio / len(x)

    model = minimize(loss, [0.0, 0.0], jac=True, method="BFGS", options={"gtol": 1e-8})
    if not model.success or not np.isfinite(model.x).all():
        raise ValueError(f"Probit fit failed: {model.message}")
    return model.x


def forecasts(snapshot):
    rates = snapshot["monthly_means"]
    older = snapshot["initial_history"]
    turns = snapshot["turns"]
    if (
        sorted(older) != months("1962-01", "1981-12")
        or sorted(rates) != months("1982-01", "2026-11")
        or turns[-1]["turn"] != "2020-04"
    ):
        raise ValueError("Coverage mismatch")
    series = older | rates
    rows = []
    last = None
    for m in months("1982-01", "2025-11"):
        cutoff, known = settled(m, turns)
        if cutoff != last:
            train = [k for k in sorted(series) if target(k) <= cutoff]
            if cutoff > m or target(train[-1]) != cutoff:
                raise ValueError("Training cutoff violation")
            y = [recession(target(k), known) for k in train]
            intercept, slope = fit([series[k] for k in train], y)
            baseline = float(np.mean(y))
            last = cutoff
        prob = float(ndtr(intercept + slope * rates[m]))
        rows.append(
            {
                "origin": m,
                "target": target(m),
                "training_end": cutoff,
                "last_announcement": known[-1]["announced"],
                "training_pairs": len(train),
                "training_contractions": sum(t["kind"] == "trough" for t in known),
                "spread": rates[m],
                "forecast": prob,
                "baseline": baseline,
                "inverted": rates[m] < 0,
            }
        )
    # Attach realized labels only after all predictions have been made.
    for row in rows:
        row["provisional"] = row["target"] > turns[-1]["turn"]
        row["actual"] = recession(row["target"], turns)
        for k in ("forecast", "baseline"):
            row[k + "_error"] = (row[k] - row["actual"]) ** 2
    return rows


def ratio(a, b):
    return a / b if b else None


def means(rows):
    n = len(rows)
    return {"n": n, **{k: ratio(sum(r[k] for r in rows), n) for k in ("forecast", "baseline", "actual")}}


def errors(rows):
    a, b = [sum(r[k + "_error"] for r in rows) / len(rows) for k in ("forecast", "baseline")]
    return {"forecast_error": a, "baseline_error": b, "skill": 1 - a / b if b else None}


def runs(rows, key):
    groups = []
    previous = False
    for r in rows:
        if r[key]:
            if not previous:
                groups.append([])
            groups[-1].append(r)
        previous = r[key]
    return groups


def warnings(rows):
    hits = sum(r["inverted"] and r["actual"] for r in rows)
    alarms = sum(r["inverted"] for r in rows)
    positive = sum(r["actual"] for r in rows)
    episodes = runs(rows, "inverted")
    return {
        "hits": hits,
        "false_alarms": alarms - hits,
        "misses": positive - hits,
        "true_negatives": len(rows) - positive - alarms + hits,
        "precision": ratio(hits, alarms),
        "recall": ratio(hits, positive),
        "false_positive_rate": ratio(alarms - hits, len(rows) - positive),
        "runs": len(episodes),
        "matched_runs": sum(any(r["actual"] for r in g) for g in episodes),
    }


def describe(rows):
    return {
        **means(rows),
        **errors(rows),
        "warnings": warnings(rows),
        "recession": means([r for r in rows if r["actual"]]),
        "expansion": means([r for r in rows if not r["actual"]]),
    }


def interval(periods, p):
    rng = np.random.default_rng(p["seed"])
    total = np.zeros((p["resamples"], 2))
    width = p["block_months"]
    for period in periods:
        a = np.array([[r["forecast_error"], r["baseline_error"]] for r in period])
        for off in range(0, len(a), width):
            starts = rng.integers(len(a), size=(len(total), 1))
            total += a[(starts + np.arange(min(width, len(a) - off))) % len(a)].sum(axis=1)
    x, y = total[total[:, 1] > 0].T
    return {"valid": len(x), "ci95": np.quantile(1 - x / y, [0.025, 0.975]).tolist() if len(x) else [None, None]}


def evaluate(snapshot, p):
    rows = forecasts(snapshot)
    main = [r for r in rows if not r["provisional"]]
    rest = rows[len(main) :]
    periods = {a: [r for r in main if a <= r["target"] <= b] for a, b in p["blocks"]}
    if (
        len(main) != p["months"]
        or len(rest) != p["provisional"]
        or [r for group in periods.values() for r in group] != main
        or any(not group for group in periods.values())
    ):
        raise ValueError("Invalid evaluation dates")
    cases = []
    for group in runs(main, "actual"):
        a, b = group[0]["target"], group[-1]["target"]
        cases.append(
            {
                "start": a,
                "end": b,
                **means(group),
                "inverted": sum(r["inverted"] for r in group),
                "without_skill": errors([r for r in main if not a <= r["target"] <= b])["skill"],
            }
        )
    bins = {}
    for low, high in [(0, 10), (10, 20), (20, 40), (40, 100)]:
        bins[f"{low}-{high}"] = means(
            [r for r in main if low / 100 <= r["forecast"] and (high == 100 or r["forecast"] < high / 100)]
        )
    return {
        "pooled": describe(main),
        "blocks": {k: describe(g) for k, g in periods.items()},
        "bootstrap": interval(periods.values(), p),
        "contractions": cases,
        "calibration": bins,
        "provisional": describe(rest),
        "extended": describe(rows),
        "min_training": min(r["training_pairs"] for r in rows),
        "min_contractions": min(r["training_contractions"] for r in rows),
    }, rows


def decide(scores, p):
    g = scores["pooled"]
    ci = scores["bootstrap"]
    blocks = scores["blocks"].values()
    if (
        len(scores["contractions"]) < p["min_episodes"]
        or g["recession"]["n"] < p["min_recession"]
        or g["expansion"]["n"] < p["min_expansion"]
        or scores["min_training"] < p["min_train"]
        or scores["min_contractions"] < p["min_train_episodes"]
        or any(b["skill"] is None for b in blocks)
        or ci["valid"] < p["min_valid"]
    ):
        return "INCONCLUSIVE"
    low, high = ci["ci95"]
    if (
        g["skill"] >= p["min_skill"]
        and low > 0
        and sum(b["skill"] > 0 for b in blocks) >= p["min_positive_blocks"]
        and g["recession"]["forecast"] > g["expansion"]["forecast"]
    ):
        return "PROMISING"
    return "REJECTED_FOR_MINIMUM" if high < p["min_skill"] else "INCONCLUSIVE"


def main():
    p = plan()
    source = Path(__file__).resolve()
    files = [source, PLAN, ROOT / p["spec"], Path(data.__file__)]
    rev = subprocess.check_output(["git", "log", "-1", "--format=%H", "--", *files], cwd=ROOT, text=True).strip()
    for path in files:
        if (
            not rev
            or subprocess.check_output(["git", "show", rev + ":" + path.relative_to(ROOT).as_posix()], cwd=ROOT)
            != path.read_bytes()
        ):
            raise ValueError("Commit frozen files before scoring")
    identity = {"plan_id": p["plan_id"], "code_revision": rev, "engine_sha256": sha(source.read_bytes())}
    run_id = fingerprint(identity)
    if RESULT.exists():
        saved = json.loads(RESULT.read_bytes())
        if saved["run_id"] != run_id:
            raise ValueError("Preserve existing record and version new study")
        print("Reusing", run_id, saved["verdict"])
        return
    raw = data.INPUT.read_bytes()
    if sha(raw) != p["input_sha256"]:
        raise ValueError("Restore frozen normalized input")
    with (data.CACHE / (p["plan_id"] + ".run.json")).open("x") as f:
        json.dump({"run_id": run_id, **identity}, f)
    scores, audit = evaluate(json.loads(raw), p)
    text = io.StringIO()
    writer = csv.DictWriter(text, fieldnames=list(audit[0]))
    writer.writeheader()
    writer.writerows(audit)
    raw = text.getvalue().encode()
    with (data.CACHE / (run_id + ".csv.gz")).open("xb") as f:
        f.write(gzip.compress(raw, mtime=0))
    result = {
        "study": p["study"],
        "run_id": run_id,
        **identity,
        "audit_sha256": sha(raw),
        "evaluated_holdout": False,
        "primary_horizon": p["primary_horizon"],
        "verdict": decide(scores, p),
        "scores": scores,
    }
    with RESULT.open("x") as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write("\n")
    print(run_id, result["verdict"])


if __name__ == "__main__":
    main()
