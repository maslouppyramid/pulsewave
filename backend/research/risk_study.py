"""Standalone RISK-01. Run from the repository root with python -m backend.research.risk_study."""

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

ROOT, REGISTRY = shared.ROOT, shared.REGISTRY
PLAN = REGISTRY / "RISK-01-v1.plan.json"
RESULT = REGISTRY / "RISK-01-v1.result.json"
H = 20


def inputs():
    p = json.loads(PLAN.read_bytes())
    parent = REGISTRY / f"development-{p['parent']}.json"
    if (
        p["plan_id"] != shared.fingerprint({k: v for k, v in p.items() if k != "plan_id"})
        or shared.sha((ROOT / p["spec"]).read_bytes()) != p["spec_sha256"]
        or shared.sha(Path(shared.__file__).read_bytes()) != p["helper_sha256"]
        or shared.sha(parent.read_bytes()) != p["parent_sha256"]
        or p["primary_horizon"] != H
    ):
        raise ValueError("Registered inputs changed")
    if p["environment"] != {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "exchange_calendars": xc.__version__,
    }:
        raise ValueError("Restore registered environment")
    return p, json.loads(parent.read_bytes())["evidence"]["risk"]["periods"]


def signals(close):
    vol = np.log(close).diff().rolling(20).std() * np.sqrt(252) * 100
    cutoff = vol.shift().rolling(252).quantile(0.75)
    return pd.DataFrame({"volatility": vol, "cutoff": cutoff, "elevated": vol > cutoff})


def hits(bars):
    """Only return origins with complete follow-up. A zero means no breach."""
    future = np.lib.stride_tricks.sliding_window_view(bars.adjClose.to_numpy()[1:], H)
    breach = future <= 0.95 * bars.adjOpen.to_numpy()[1 : len(bars) - H + 1, None]
    return np.where(breach.any(axis=1), 1 + breach.argmax(axis=1), 0)


def forecasts(bars, p):
    x = signals(bars.adjClose)
    x.index.name = "origin"
    for first, last in p["blocks"]:
        past = bars[bars.index.year < first]
        train = x.iloc[272 : len(past) - H].copy()
        train["event"] = hits(past)[272:] > 0
        counts = train.groupby("elevated").size().reindex([False, True], fill_value=0)
        supported = bool(counts.min() >= p["min_training_per_state"])
        base = train.event.mean()
        rates = train.groupby("elevated").event.mean()
        block = bars.loc[str(first) : str(last)]
        f = x.loc[block.index[:-H]].copy()
        f.index.name = "origin"
        f["block"] = first
        f["training_end"] = past.index[-1]
        f["last_training_origin"] = train.index[-1]
        f["training_ordinary"], f["training_elevated"] = counts.tolist()
        f["supported"] = supported
        f["baseline"] = base
        f["forecast"] = f.elevated.map(rates) if supported else base
        f["entry"] = block.index[1 : len(block) - H + 1]
        f["endpoint"] = block.index[H:]
        f["hit"] = hits(block)
        f["event"] = f.hit.gt(0).astype(int)
        for k in ("forecast", "baseline"):
            f[k + "_error"] = (f[k] - f.event) ** 2
        if (
            train.isna().any().any()
            or f.isna().any().any()
            or f.empty
            or train.index[-1] != past.index[-H - 1]
            or past.index[-1] >= f.index.min()
            or f.endpoint.iloc[-1] != block.index[-1]
        ):
            raise ValueError("Invalid pairing or cutoff")
        yield f


def ratio(n, d):
    return float(n / d) if d else None


def errors(f):
    if f.empty:
        return {"n": 0, "forecast_error": None, "baseline_error": None, "skill": None}
    a, b = float(f.forecast_error.mean()), float(f.baseline_error.mean())
    return {"n": len(f), "forecast_error": a, "baseline_error": b, "skill": 1 - a / b if b else None}


def describe(f):
    calibration = {}
    for flag, key in [(True, "elevated"), (False, "ordinary")]:
        g = f[f.elevated == flag]
        calibration[key] = dict(
            n=len(g),
            events=int(g.event.sum()),
            **{k: float(g[k].mean()) if len(g) else None for k in ("baseline", "forecast", "event")},
        )
    tp, fn = [z["events"] for z in calibration.values()]
    fp = calibration["elevated"]["n"] - tp
    tn = calibration["ordinary"]["n"] - fn
    return dict(
        **errors(f),
        calibration=calibration,
        events=tp + fn,
        warnings={
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "tn": tn,
            "frequency": ratio(tp + fp, len(f)),
            "precision": ratio(tp, tp + fp),
            "recall": ratio(tp, tp + fn),
            "false_share": ratio(fp, tp + fp),
            "false_positive_rate": ratio(fp, fp + tn),
        },
    )


def episodes(hit, elevated):
    """Session offsets are local to each test block. Merge inclusive forward windows."""
    groups = []
    for t in np.flatnonzero(hit).tolist():
        if not groups or t + 1 > groups[-1][-1] + H:
            groups.append([])
        groups[-1].append(t)
    for members in groups:
        first = min(t + int(hit[t]) for t in members)
        strict = [t for t in members if elevated[t] and t + hit[t] == first]
        prior = np.flatnonzero(elevated[max(0, first - H) : first])
        yield {
            "start": members[0] + 1,
            "end": members[-1] + H,
            "first": first,
            "lead": first - strict[0] if strict else None,
            "any_member": bool(elevated[members].any()),
            "recent": bool(len(prior)),
            "origins": len(members),
        }


def episode_summary(records):
    leads = [e["lead"] for e in records if e["lead"] is not None]
    return {
        "total": len(records),
        "warned": len(leads),
        "missed": len(records) - len(leads),
        "any_member": sum(e["any_member"] for e in records),
        "recent": sum(e["recent"] for e in records),
        "median_lead": float(np.median(leads)) if leads else None,
    }


def interval(frames, p):
    rng = np.random.Generator(np.random.PCG64(p["seed"]))
    loss = np.zeros((p["resamples"], 2))
    for f in frames:
        n = len(f)
        width = p["min_block_length"]
        a = f[["forecast_error", "baseline_error"]].to_numpy()
        prefix = np.vstack((np.zeros(2), np.tile(a, (2, 1)).cumsum(axis=0)))
        for start in range(0, n, width):
            at = rng.integers(n, size=len(loss))
            loss += prefix[at + min(n - start, width)] - prefix[at]
    a, b = loss[loss[:, 1] > 0].T
    ci = np.quantile(1 - a / b, [0.025, 0.975]).tolist() if len(a) else [None, None]
    return {"valid": len(a), "ci95": ci}


def decide(scores, p):
    blocks = list(scores["blocks"].values())
    pool = scores["pooled"]
    if (
        len(blocks) != len(p["blocks"])
        or any(not b["supported"] or b["skill"] is None or not b["episodes"]["total"] for b in blocks)
        or min(x["n"] for x in pool["calibration"].values()) < p["min_development_per_state"]
        or pool["episodes"]["total"] < p["min_episodes"]
        or scores["disjoint"]["n"] < p["min_disjoint"]
        or scores["bootstrap"]["valid"] < p["min_valid"]
    ):
        return "INCONCLUSIVE"
    low, high = scores["bootstrap"]["ci95"]
    if pool["skill"] >= p["min_skill"] and low > 0 and sum(b["skill"] > 0 for b in blocks) >= p["min_positive_blocks"]:
        return "PROMISING"
    return "REJECTED_FOR_MINIMUM" if high < p["min_skill"] else "INCONCLUSIVE"


def evaluate(bars, p, parent):
    frames = list(forecasts(bars, p))
    all_dates = pd.concat(frames)
    disjoint = pd.concat([f.iloc[::H] for f in frames])
    if (
        len(all_dates) != p["expected_origins"]
        or len(disjoint) != p["expected_disjoint"]
        or not all_dates.index.is_unique
    ):
        raise ValueError("Sample mismatch")
    blocks, events, omissions = {}, [], []
    for f in frames:
        row = f.iloc[0]
        key = str(row.block)
        b = describe(f)
        for k, old in [("elevated", "on"), ("ordinary", "off")]:
            obs, expected = b["calibration"][k], parent[key][old]
            if obs["n"] != expected["n"] or obs["events"] != round(expected["event_pct"] * expected["n"] / 100):
                raise ValueError("Parent count mismatch in " + key)
        found = list(episodes(f.hit.to_numpy(), f.elevated.to_numpy()))
        events.extend(found)
        blocks[key] = dict(
            **b,
            episodes=episode_summary(found),
            supported=bool(row.supported),
            training_end=str(row.training_end.date()),
            training_ordinary=int(row.training_ordinary),
            training_elevated=int(row.training_elevated),
        )
        # Remove every origin with [t+1,t+H] intersecting the episode.
        for i, e in enumerate(found, 1):
            exclude = f.index[max(0, e["start"] - H) : e["end"]]
            omissions.append(dict(block=key, episode=i, **errors(all_dates.drop(exclude))))
    scores = {
        "blocks": blocks,
        "pooled": dict(**describe(all_dates), episodes=episode_summary(events)),
        "disjoint": describe(disjoint),
        "bootstrap": interval(frames, p),
        "leave_episode_out": omissions,
    }
    return scores, all_dates


def main():
    p, parent = inputs()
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
            raise ValueError("Version a new study. Preserve the recorded trial.")
        print("Reusing", run_id, saved["verdict"])
        return
    bars = shared.load_spy(p)
    private = shared.CACHE / "risk"
    private.mkdir(exist_ok=True)
    with (private / (p["plan_id"] + ".run.json")).open("x") as marker:
        json.dump(dict(run_id=run_id, **identity), marker)
    scores, audit = evaluate(bars, p, parent)
    verdict = decide(scores, p)
    csv = audit.to_csv(date_format="%Y-%m-%d").encode()
    with (private / (run_id + ".csv.gz")).open("xb") as out:
        out.write(gzip.compress(csv, mtime=0))
    result = dict(
        study=p["study"],
        parent=p["parent"],
        run_id=run_id,
        **identity,
        audit_sha256=shared.sha(csv),
        verdict=verdict,
        evaluated_holdout=False,
        primary_horizon=H,
        scores=scores,
    )
    with RESULT.open("x") as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write("\n")
    print(run_id, verdict)


if __name__ == "__main__":
    main()
