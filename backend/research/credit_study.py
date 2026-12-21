"""CREDIT-01. Run python -m backend.research.credit_study from the repository root."""

from __future__ import annotations

import csv
import gzip
import io
import json
import platform
import subprocess
from pathlib import Path

import numpy as np
import scipy
from scipy.special import ndtr

from . import credit_data as data
from . import curve_study as tools

ROOT = tools.ROOT


def plan():
    p = json.loads(data.PLAN.read_bytes())
    sources = {
        "spec": ROOT / p["spec"],
        "data": Path(data.__file__),
        "chronology": Path(data.chronology.__file__),
        "tools": Path(tools.__file__),
    }
    if p["plan_id"] != tools.fingerprint({k: v for k, v in p.items() if k != "plan_id"}) or any(
        tools.sha(path.read_bytes()) != p[k + "_sha256"] for k, path in sources.items()
    ):
        raise ValueError("Registered protocol changed")
    if p["environment"] != {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__}:
        raise ValueError("Restore registered environment")
    return p


def shift(month, n):
    return str(np.datetime64(month, "M") + np.timedelta64(n, "M"))


def onsets(turns):
    return [shift(t["turn"], 1) for t in turns if t["kind"] == "peak"]


def event(m, starts):
    return next((s for s in starts if m < s <= tools.target(m)), None)


def forecasts(snapshot, lag):
    ebp, turns = snapshot["ebp"], snapshot["turns"]
    if sorted(ebp) != tools.months("1973-01", "2026-11") or turns[-1]["turn"] != "2020-04":
        raise ValueError("Unexpected coverage")
    rows = []
    last = None
    for m in tools.months("1984-01", "2025-11"):
        cutoff, released = tools.settled(m, turns)
        if cutoff != last:
            training = tools.months(shift("1973-01", lag), shift(cutoff, -12))
            if cutoff > m or tools.target(training[-1]) != cutoff:
                raise ValueError("Unsettled training outcome")
            starts = onsets(released)
            x = [ebp[shift(t, -lag)] for t in training]
            ids = [event(t, starts) for t in training]
            y = [int(s is not None) for s in ids]
            intercept, slope = tools.fit(x, y)
            base = sum(y) / len(y)
            count = len(set(ids) - {None})
            threshold = float(np.quantile(x, 0.90, method="linear"))
            last = cutoff
        value = ebp[shift(m, -lag)]
        rows.append(
            {
                "origin": m,
                "reading_month": shift(m, -lag),
                "end": tools.target(m),
                "last_announcement": released[-1]["announced"],
                "training_end": cutoff,
                "training_n": len(training),
                "training_onsets": count,
                "ebp": value,
                "forecast": float(ndtr(intercept + slope * value)),
                "baseline": base,
                "threshold": threshold,
                "alert": value >= threshold,
            }
        )
    starts = onsets(turns)
    for r in rows:
        r["onset"] = event(r["origin"], starts)
        r["actual"] = int(r["onset"] is not None)
        r["provisional"] = r["end"] > turns[-1]["turn"]
        for k in ("forecast", "baseline"):
            r[k + "_error"] = (r[k] - r["actual"]) ** 2
    return rows


def warnings(rows):
    hits = sum(r["alert"] and r["actual"] for r in rows)
    alerts = sum(r["alert"] for r in rows)
    yes = sum(r["actual"] for r in rows)
    groups = tools.runs(rows, "alert")
    return {
        "hits": hits,
        "false_alarms": alerts - hits,
        "misses": yes - hits,
        "true_negatives": len(rows) - yes - alerts + hits,
        "precision": tools.ratio(hits, alerts),
        "recall": tools.ratio(hits, yes),
        "false_positive_rate": tools.ratio(alerts - hits, len(rows) - yes),
        "runs": len(groups),
        "matched_runs": sum(any(r["actual"] for r in group) for group in groups),
    }


def describe(rows):
    return {
        **tools.means(rows),
        **tools.errors(rows),
        "warnings": warnings(rows),
        "positive": tools.means([r for r in rows if r["actual"]]),
        "negative": tools.means([r for r in rows if not r["actual"]]),
    }


def episodes(rows):
    cases = []
    for onset in sorted({r["onset"] for r in rows if r["actual"]}):
        group = [r for r in rows if r["onset"] == onset]
        alerts = [r["origin"] for r in group if r["alert"]]
        other = [r for r in rows if r["onset"] != onset]
        cases.append(
            {
                "onset": onset,
                **tools.means(group),
                "alert_months": len(alerts),
                "first_alert": min(alerts) if alerts else None,
                "lead": len(tools.months(min(alerts), onset)) - 1 if alerts else None,
                "without_skill": tools.errors(other)["skill"] if other else None,
            }
        )
    return cases


def evaluate(snapshot, p):
    rows = forecasts(snapshot, 1)
    lagged = forecasts(snapshot, 2)
    groups = {a: [r for r in rows if a <= r["origin"] <= b] for a, b in p["blocks"]}
    settled = [r for r in rows if not r["provisional"]]
    if (
        len(rows) != p["months"]
        or len(settled) != p["settled"]
        or [r for group in groups.values() for r in group] != rows
        or [r["origin"] for r in rows] != [r["origin"] for r in lagged]
    ):
        raise ValueError("Coverage mismatch")
    bins = {
        f"{a}-{b}": tools.means([r for r in rows if a / 100 <= r["forecast"] and (b == 100 or r["forecast"] < b / 100)])
        for a, b in [(0, 10), (10, 20), (20, 40), (40, 100)]
    }
    scores = {
        "pooled": describe(rows),
        "blocks": {k: describe(g) for k, g in groups.items()},
        "episodes": episodes(rows),
        "bootstrap": tools.interval(groups.values(), p),
        "calibration": bins,
        "settled": describe(settled),
        "provisional": describe(rows[len(settled) :]),
        "after_paper": describe([r for r in rows if r["origin"] >= "2016-05"]),
        "lag2": describe(lagged),
        "min_training": min(r["training_n"] for r in rows),
        "min_training_onsets": min(r["training_onsets"] for r in rows),
    }
    return scores, [{"lag": lag, **r} for lag, series in [(1, rows), (2, lagged)] for r in series]


def decide(s, p):
    g = s["pooled"]
    blocks = s["blocks"].values()
    ci = s["bootstrap"]
    if (
        s["min_training"] < p["min_train"]
        or s["min_training_onsets"] < p["min_train_events"]
        or len(s["episodes"]) < p["min_events"]
        or g["positive"]["n"] < p["min_positive"]
        or g["negative"]["n"] < p["min_negative"]
        or ci["valid"] < p["min_valid"]
        or len(blocks) != len(p["blocks"])
        or any(z["skill"] is None for z in blocks)
    ):
        return "INCONCLUSIVE"
    low, high = ci["ci95"]
    if (
        g["skill"] >= p["min_skill"]
        and low > 0
        and sum(z["skill"] > 0 for z in blocks) >= p["min_positive_blocks"]
        and g["positive"]["forecast"] > g["negative"]["forecast"]
    ):
        return "PROMISING_RETROSPECTIVE"
    return "REJECTED_FOR_MINIMUM" if high < p["min_skill"] else "INCONCLUSIVE"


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
            raise ValueError("Commit frozen files before scoring")
    identity = {"plan_id": p["plan_id"], "code_revision": rev, "engine_sha256": tools.sha(source.read_bytes())}
    run_id = tools.fingerprint(identity)
    if data.RESULT.exists():
        saved = json.loads(data.RESULT.read_bytes())
        if saved["run_id"] != run_id:
            raise ValueError("Preserve earlier trial")
        print("Reusing", run_id, saved["verdict"])
        return
    raw = data.INPUT.read_bytes()
    if tools.sha(raw) != p["input_sha256"]:
        raise ValueError("Restore registered input")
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
        "audit_sha256": tools.sha(raw),
        "evaluated_holdout": False,
        "primary_horizon": p["primary_horizon"],
        "vintages": p["vintages"],
        "verdict": decide(scores, p),
        "scores": scores,
    }
    with data.RESULT.open("x") as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write("\n")
    print(run_id, result["verdict"])


if __name__ == "__main__":
    main()
