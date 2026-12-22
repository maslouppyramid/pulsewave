"""Independent RS-06 logic and post-score, distance-controlled breakout check."""

import json

import numpy as np
import pandas as pd

from . import stock_strength as study
from .industry_rotation import require


def classify(c, mapping):
    """Direct array calculations. Use previous highs and today's close only."""
    names = sorted(mapping)
    stocks = c[names].to_numpy()
    ratios = stocks / c[[mapping[s] for s in names]].to_numpy()
    market = stocks / c.SPY.to_numpy()[:, None]

    def exceeds(x, h):
        result = np.zeros_like(x, dtype=bool)
        result[h:] = x[h:] > x[:-h]
        return result

    def highs(x):
        result = np.full_like(x, np.nan)
        result[63:] = np.lib.stride_tricks.sliding_window_view(x[:-1], 63, axis=0).max(axis=-1)
        return result

    strong = exceeds(ratios, 63)
    prior = np.zeros_like(strong)
    prior[84:] = strong[83:-1] & strong[63:-21]
    step = exceeds(ratios, 21)
    sustained = np.zeros_like(strong)
    sustained[63:] = step[63:] & step[42:-21] & step[21:-42]
    ceiling = highs(stocks)
    br = (ratios > highs(ratios)) & (stocks < ceiling)
    masks = [exceeds(market, 63), strong, br, sustained, prior & ~strong]
    vol = np.full_like(stocks, np.nan)
    vol[63:] = np.lib.stride_tricks.sliding_window_view(stocks[1:] / stocks[:-1] - 1, 63, axis=0).std(axis=-1, ddof=1)
    verified = {}
    extra = {}
    for rule, m in zip(study.RULES, masks, strict=True):
        last = np.full(len(names), -100)
        for i in range(1, len(c)):
            entered = np.flatnonzero(m[i] & ~m[i - 1] & (last <= i - 21))
            last[entered] = i
            if not len(entered) or c.index[i].year < 2016:
                continue
            pool = ~m[i] & (last <= i - 21)
            if rule == "Fade":
                pool &= prior[i]
            if rule == "Breakout":
                pool &= stocks[i] < ceiling[i]
            for j in entered:
                same = [z for z in np.flatnonzero(pool) if mapping[names[z]] == mapping[names[j]]]
                match = min(same, key=lambda z: abs(vol[i, z] - vol[i, j])) if same else None
                key = (rule, str(c.index[i].date()), names[j])
                verified[key] = (i, names[match] if match is not None else "")
                if rule == "Breakout" and match is not None:
                    distance = 1 - stocks[i] / ceiling[i]
                    tight = [
                        z
                        for z in same
                        if abs(distance[j] - distance[z]) <= 0.01 and 2 / 3 <= vol[i, z] / vol[i, j] <= 1.5
                    ]
                    alt = min(tight, key=lambda z: abs(vol[i, z] - vol[i, j])) if tight else None
                    extra[key] = (
                        distance[j],
                        distance[match],
                        names[alt] if alt is not None else "",
                        distance[alt] if alt is not None else None,
                    )
    return verified, extra


def review():
    doc = json.loads(study.RESULT.read_text())
    for k, v in doc["audits"].items():
        require(study.digest(study.AUDIT / (k + ".csv")) == v, "Ledger mismatch")
    c, o, mapping = study.inputs()
    check, extra = classify(c, mapping)
    signals = pd.read_csv(study.AUDIT / "signals.csv", keep_default_na=False)
    expected = {(r.rule, r.date, r.stock): (r.i, r.peer) for r in signals.itertuples()}
    require(check == expected and len(check) == len(signals), "Classification or control drift")
    events = pd.read_csv(study.AUDIT / "events.csv", keep_default_na=False)
    px = {k: c[k].to_numpy() for k in c}
    op = {k: o[k].to_numpy() for k in o}
    pairs = []
    for r in events.itertuples():
        key = (r.rule, r.date, r.stock)
        i, peer = check[key]
        end = i + r.h
        require(str(c.index[i + 1].date()) == r.entry and str(c.index[end].date()) == r.exit, "Execution dates")
        require(mapping[r.stock] == r.industry, "Mapping")
        benchmark = "SPY" if r.rule == "Market" else r.industry

        def evaluate(s, i=i, end=end, rule=r.rule, benchmark=benchmark):
            bought, retained = (benchmark, s) if rule == "Fade" else (s, benchmark)
            net = px[bought][end] * 999 / (op[bought][i + 1] * 1001) - 1
            delta = net - (px[retained][end] / op[retained][i + 1] - 1)
            top = max(px[s][i - 63 : i])
            day = next((d - i for d in range(i + 1, end + 1) if px[s][d] > top), 0)
            return net, delta, day

        net, gap, lead = evaluate(r.stock)
        require(abs(gap - r.gap) < 1e-10 and abs(net - r.net) < 1e-10 and lead == r.lead, "Decision mismatch")
        if peer:
            _, d, l = evaluate(peer)
            require(abs(float(r.peer_gap) - d) < 1e-10 and l == int(float(r.peer_lead)), "Peer mismatch")
        if r.h == 21 and key in extra:
            x, y, alt, z = extra[key]
            if alt:
                _, g, delay = evaluate(alt)
                pairs.append((r.date, x, y, z, lead > 0, l > 0, delay > 0, gap - g))
            else:
                pairs.append((r.date, x, y, np.nan, lead > 0, l > 0, False, np.nan))
    for (rule, h), g in events.groupby(["rule", "h"]):
        rec = doc["rules"][rule][str(h)]
        require(len(g) == rec["n"] and abs(g.gap.mean() - rec["gap"]) < 1e-10, "Mean or count")
    t = pd.DataFrame(pairs, columns=["date", "distance", "peer", "tight", "hit", "peer_hit", "control", "advantage"])
    u = t.dropna().copy()
    u["gap"] = u.hit.astype(int) - u.control.astype(int)
    ci = study.bands(u, pd.period_range("2016-01", c.index[-22], freq="M").astype(str))["ci95"]
    out = {
        "verified_signals": len(signals),
        "verified_outcomes": len(events),
        "post_score_breakout_21": {
            "original_pairs": len(t),
            "distance": float(t.distance.median()),
            "peer_distance": float(t.peer.median()),
            "tight_pairs": len(u),
            "alert_distance": float(u.distance.median()),
            "control_distance": float(u.tight.median()),
            "rate": float(u.hit.mean()),
            "control_rate": float(u.control.mean()),
            "difference": float(u.gap.mean()),
            "ci95": ci,
            "mean_net_difference": float(u.advantage.mean()),
        },
    }
    text = json.dumps(out, indent=2, allow_nan=False) + "\n"
    target = study.REG / "RS-06.review.json"
    if target.exists():
        require(target.read_text() == text, "Audit changed")
    else:
        with target.open("x") as stream:
            stream.write(text)
    print(text)


if __name__ == "__main__":
    review()
