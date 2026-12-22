"""RS-03. Comparative alert research only. Protocol in docs/RS-03_SPEC.md."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import industry_rotation as etf
from . import relative_strength_study as pilot
from .industry_rotation import require
from .relative_strength_study import CACHE, REG, ROOT, digest

PLAN = REG / "RS-03.plan.json"
RESULT = REG / "RS-03.result.json"
AUDIT = CACHE / "rs03"
RULES = ("EARLY", "ACCEL", "FADE")


def monthly(p, v=None):
    """Use actual completed month-ends. A following session is necessary for fills."""
    first = np.flatnonzero(~p.index.to_period("M").duplicated())
    require(p.index.is_unique and p.index.is_monotonic_increasing and list(p) == sorted(p), "calendar or order")
    end = first[1:] - 1
    closes = p.iloc[end]
    require(
        closes.index.to_period("M").equals(pd.period_range(closes.index[0], periods=len(end), freq="M")),
        "missing month",
    )
    if v is not None:
        require((v.iloc[first[12:]] > 0).all().all(), "no execution volume")
        closes = closes.where(v.iloc[end] > 0)
    scores = closes.div(closes.shift(11)).iloc[11:]
    rank = scores.rank(axis=1, ascending=False, method="first")
    fills = p.iloc[first[12:]].set_axis(rank.index)
    return rank, {h: fills.shift(-h) / fills - 1 for h in [1, 3]}


def classify(r, rule, french=False):
    """Only current and earlier ranks enter these masks."""
    top, half, step = (10, 24, 6) if french else (4, 9, 2)
    prev = r.shift(1)
    gain = prev - r
    prior = gain.shift()
    valid = gain.notna() & prior.notna()
    band = valid & (r > top) & (r <= half)
    if rule == "EARLY":
        return band, band & (prev > half)
    if rule == "ACCEL":
        fast = band & (gain >= step)
        return fast, fast & (prior > 0) & (gain > prior)
    require(rule == "FADE", "rule")
    leaders = valid & (r <= top)
    return leaders, leaders & (gain < 0)


def panel(r, rule, french=False):
    eligible, signal = classify(r, rule, french)
    i, j = np.nonzero(eligible.to_numpy())
    i, j = i[i < len(r) - 3], j[i < len(r) - 3]
    path = r.to_numpy()[i[:, None] + [1, 2, 3], j[:, None]]
    complete = np.isfinite(path).all(axis=1)
    event = path <= (10 if french else 4)
    if rule == "FADE":
        event = ~event
    count = event.sum(axis=1)
    return pd.DataFrame(
        {
            "i": i,
            "j": j,
            "month": r.index[i].strftime("%Y-%m"),
            "symbol": r.columns[j],
            "rank": r.to_numpy()[i, j].astype(int),
            "gain": (r.shift() - r).to_numpy()[i, j].astype(int),
            "alert": signal.to_numpy()[i, j],
            "complete": complete,
            "hit": (count > 0) & complete,
            "lead": np.where((count > 0) & complete, event.argmax(axis=1) + 1, 0),
            "at_three": event[:, 2] & complete,
        }
    )


def counts(t, n, extra=False):
    # Per month and stratum: alert observations, alert hits, controls, control hits.
    stratum = t["rank"].to_numpy()
    if extra:
        stratum = stratum * 2 + (t.gain.to_numpy() >= 4)
    _, s = np.unique(stratum, return_inverse=True)
    data = np.zeros((n, len(np.unique(s)), 4))
    a = t.alert.to_numpy().astype(int)
    h = t.hit.to_numpy().astype(int)
    np.add.at(data, (t.i.to_numpy() - 2, s), np.stack([a, a * h, 1 - a, (1 - a) * h], axis=1))
    return data


def standardized(totals):
    """Equivalent to within-rank least squares on a binary alert with rank fixed effects."""
    a, x, c, z = np.moveaxis(totals, -1, 0)
    den = np.maximum(a + c, 1.0)
    w = np.sum(a * c / den, axis=-1)
    hit = np.sum(x * c / den, axis=-1)
    base = np.sum(z * a / den, axis=-1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return hit / w, base / w, (hit - base) / w


def number(x):
    return float(x) if np.isfinite(x) else None


def contrast(data):
    a, c, d = standardized(data.sum(axis=0))
    support = (data.sum(axis=0)[:, [0, 2]] > 0).all(axis=1)
    return {"alert": number(a), "control": number(c), "lift": number(d), "strata": int(support.sum())}


def bootstrap(data):
    n = len(data)
    rng = np.random.default_rng(603)
    starts = rng.integers(n, size=(10000, (n + 5) // 6))
    draws = ((starts[:, :, None] + np.arange(6)) % n).reshape(10000, -1)[:, :n]
    weight = np.zeros((10000, n))
    np.add.at(weight, (np.arange(10000)[:, None], draws), 1)
    totals = (weight @ data.reshape(n, -1)).reshape(10000, -1, 4)
    d = standardized(totals)[2]
    d = d[np.isfinite(d)]

    def bounds(q):
        return np.quantile(d, [q, 1 - q]).tolist() if len(d) else [None, None]

    return {"valid": len(d), "ci95": bounds(0.025), "family": bounds(0.025 / 3)}


def cooldown(t):
    last = {}
    keep = []
    for row in t.itertuples():
        ok = not row.alert or row.i - last.get(row.symbol, -10) >= 3
        if row.alert and ok:
            last[row.symbol] = row.i
        keep.append(ok)
    return t.loc[keep]


def nearby(t):
    controls = {i: g for i, g in t.loc[~t.alert].groupby("i")}
    pairs = []
    for row in t.loc[t.alert].itertuples():
        if row.i not in controls:
            continue
        pool = controls[row.i]
        chosen = min(pool.itertuples(), key=lambda other: (abs(other.rank - row.rank), other.rank))
        if abs(chosen.rank - row.rank) <= 2:
            pairs.append((row.i, row.j, chosen.j, int(row.hit) - int(chosen.hit)))
    return pd.DataFrame(pairs, columns=["i", "asset", "peer", "gap"])


def trade(a, b, fade, bp):
    """Switch now, liquidate the replacement vs hold the comparator without trading."""
    c = bp / 10000
    after = (1 - c) / (1 + c)
    chosen, held = (b, a) if fade else (a, b)
    gap = 10000 * ((1 + chosen) * after - (1 + held))
    return {
        "n": len(gap),
        "gap_bp": number(gap.mean()),
        "ahead": number((gap > 0).mean()),
        "loss_share": number((a < 0).mean()),
    }


def economics(r, returns, t, pairs, fade):
    alerts = t.loc[t.alert]
    out = {}
    for h, y in returns.items():
        universe = y.where(r.notna()).mean(axis=1)
        a = y.to_numpy()[alerts.i, alerts.j]
        b = universe.to_numpy()[alerts.i]
        require(np.isfinite([a, b]).all(), "outcome coverage")
        for bp in [10] if h == 1 else [0, 10, 25]:
            out[f"universe_{h}m_{bp}bp"] = trade(a, b, fade, bp)
            if len(pairs):
                out[f"nearby_{h}m_{bp}bp"] = trade(
                    y.to_numpy()[pairs.i, pairs.asset], y.to_numpy()[pairs.i, pairs.peer], fade, bp
                )
    return out


def verdict(s):
    periods = s["periods"]
    limits = []
    if min(s["alerts"], s["controls"]) < 60:
        limits.append("fewer than 60 alerts or controls")
    if s["months"] < 36:
        limits.append("fewer than 36 signal months")
    if s["matched"]["strata"] < 3:
        limits.append("fewer than three shared ranks")
    if s["valid"] < 9900:
        limits.append("insufficient valid draws")
    if len(periods) != 4 or any(g["n"] < 10 or g["lift"] is None for g in periods):
        limits.append("insufficient era coverage")
    if limits:
        return "INCONCLUSIVE", limits
    if s["family"][1] < 0.10:
        return "REJECTED_FOR_MINIMUM", []
    if (
        s["matched"]["lift"] >= 0.10
        and s["family"][0] > 0
        and sum(g["lift"] > 0 for g in periods) >= 3
        and (s["suppressed"]["lift"] or 0) > 0
    ):
        return "PROMISING", []
    return "INCONCLUSIVE", []


def analyze(t, r, rule, returns=None):
    full = t.loc[t.complete]
    a = full.loc[full.alert]
    b = full.loc[~full.alert]
    n = len(r) - 5
    data = counts(full, n)
    s = {
        "alerts": len(a),
        "months": int(a.i.nunique()),
        "funds": int(a.symbol.nunique()),
        "hits": int(a.hit.sum()),
        "misses": int((~a.hit).sum()),
        "controls": len(b),
        "control_hits": int(b.hit.sum()),
        "incomplete": len(t) - len(full),
        "raw": number(a.hit.mean()),
        "control_rate": number(b.hit.mean()),
        "recall": number(a.hit.sum() / full.hit.sum()),
        "lead_counts": [int(a.lead.eq(x).sum()) for x in [1, 2, 3]],
        "at_three": number(a.at_three.mean()),
        "matched": contrast(data),
    }
    if returns is None:
        return s
    s.update(bootstrap(data))
    s["suppressed"] = contrast(counts(cooldown(t).loc[lambda g: g.complete], n))
    if rule == "ACCEL":
        s["gain_control"] = contrast(counts(full, n, True))
    pairs = nearby(full)
    s["nearby"] = {"pairs": len(pairs), "unmatched": len(a) - len(pairs), "lift": number(pairs.gap.mean())}
    s["economic"] = economics(r, returns, t, pairs, rule == "FADE")
    index = r.index[2:-3]
    periods = []
    for start, end in [(2016, 2018), (2019, 2021), (2022, 2024), (2025, 2026)]:
        block = data[(index.year >= start) & (index.year <= end)]
        periods.append(dict(start=start, n=int(block[:, :, 0].sum()), **contrast(block)))
    s["periods"] = periods
    s["verdict"], s["support_issues"] = verdict(s)
    return s


def inputs():
    plan = json.loads(PLAN.read_bytes())
    for path, value in plan["source_hashes"].items():
        require(digest(ROOT / path) == value, "Restore " + path)
    p, v, _, _ = etf.load()
    r, forward = monthly(p, v)
    french = monthly(pilot.industry("Value").loc["1978-12":"2016-01"])[0].loc["1979-11":"2015-12"]
    require(len(r) == 132 and len(french) == 434, "Calendar changed")
    return r, forward, french


def main():
    r, y, f = inputs()
    reports = {}
    audits = []
    for rule in RULES:
        rows = panel(r, rule)
        audits.append(rows.assign(rule=rule))
        report = analyze(rows, r, rule, y)
        report["earlier_49"] = analyze(panel(f, rule, True), f, rule)
        reports[rule] = report
    latest = r.iloc[-1].sort_values().index
    snapshots = {
        s: {
            "rank": int(r[s].iloc[-1]),
            "prior": int(r[s].iloc[-2]),
            "previous": int(r[s].iloc[-3]),
            "flags": [rule for rule in RULES if classify(r, rule)[1][s].iloc[-1]],
        }
        for s in latest
    }
    audit = pd.concat(audits).to_csv(index=False)
    result = {
        "study": "RS-03",
        "parent": ["RS-02", "RS-01"],
        "evaluated_holdout": False,
        "plan_sha256": digest(PLAN),
        "engine_sha256": digest(Path(__file__)),
        "audit_sha256": hashlib.sha256(audit.encode()).hexdigest(),
        "start": str(r.index[2].date()),
        "end": str(r.index[-4].date()),
        "n_months": len(r) - 5,
        "signals": reports,
        "unscored_as_of": str(r.index[-1].date()),
        "latest": snapshots,
    }
    saved = json.dumps(result, allow_nan=False, indent=2) + "\n"
    if RESULT.exists():
        require(RESULT.read_text() == saved, "Changed RS-03. Preserve this record and register a new ID.")
        print("Exact RS-03 replay")
    else:
        with RESULT.open("x") as out:
            out.write(saved)
    AUDIT.mkdir(exist_ok=True)
    (AUDIT / "episodes.csv").write_text(audit)
    for k, s in reports.items():
        print(k, s["verdict"], s["alerts"], s["matched"], s["family"])


if __name__ == "__main__":
    main()
