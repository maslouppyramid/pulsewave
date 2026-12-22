"""RS-06. Development stock alerts only. See docs/RS-06_SPEC.md."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .industry_rotation import require
from .relative_strength_study import CACHE, REG, ROOT, digest

PLAN = REG / "RS-06.plan.json"
RESULT = REG / "RS-06.result.json"
AUDIT = CACHE / "rs06"
RULES = ("Market", "Industry", "Breakout", "Persistent", "Fade")


def roster(groups, splits):
    names = [s for bucket in groups.values() for s in bucket]
    require(len(set(names)) == len(names) and all(len(v) >= 2 for v in groups.values()), "Peer set")
    require(
        set(names) <= set(splits["dev"]) and not (set(names) | set(groups) | {"SPY"}) & set(splits["holdout"]),
        "Development only",
    )
    return {s: g for g, bucket in groups.items() for s in bucket}


def inputs():
    plan = json.loads(PLAN.read_bytes())
    mapping = roster(
        plan["groups"], json.loads((ROOT / "backend/research/benchmark_universe.json").read_bytes())["splits"]
    )
    for path, sha in plan["source_hashes"].items():
        require(digest(ROOT / path) == sha, "Restore " + path)
    close = {}
    opening = {}
    for s in ["SPY", *sorted(mapping), *sorted(plan["groups"])]:
        if s in plan["groups"]:
            raw = json.loads((CACHE / "rs02" / (s + ".json")).read_bytes())["chart"]["result"][0]
            require(raw["meta"]["symbol"] == s and raw["meta"]["currency"] == "USD", "Wrong ETF")
            idx = (
                pd.to_datetime(raw["timestamp"], unit="s", utc=True)
                .tz_convert("America/New_York")
                .tz_localize(None)
                .normalize()
            )
            q = pd.DataFrame(raw["indicators"]["quote"][0], index=idx)
            q["adjClose"] = raw["indicators"]["adjclose"][0]["adjclose"]
            q["adjOpen"] = q.open * q.adjClose / q.close
        else:
            q = pd.DataFrame(
                json.loads((CACHE / ("hist20y" if s == "SPY" else "benchmark20y") / (s + ".json")).read_bytes())
            )
            q.index = pd.to_datetime(q.date.str[:10])
        q = q.loc["2015":"2026-12-11"]
        require(
            q.index.is_unique
            and q.index.is_monotonic_increasing
            and (s == "SPY" or q.index.equals(close["SPY"].index)),
            s + " calendar",
        )
        x = q[["adjClose", "adjOpen", "volume"]].to_numpy()
        require(np.isfinite(x).all() and (x > 0).all(), s + " incomplete")
        close[s], opening[s] = q.adjClose, q.adjOpen
    return pd.DataFrame(close), pd.DataFrame(opening), mapping


def conditions(stock, spy, industry):
    market = stock / spy
    rel = stock / industry
    strong = rel > rel.shift(63)
    past = strong.shift(1, fill_value=False) & strong.shift(21, fill_value=False)
    below = stock < stock.shift().rolling(63).max()
    masks = {
        "Market": market > market.shift(63),
        "Industry": strong,
        "Breakout": (rel > rel.shift().rolling(63).max()) & below,
        "Persistent": (rel > rel.shift(21)) & (rel.shift(21) > rel.shift(42)) & (rel.shift(42) > rel.shift(63)),
        "Fade": past & ~strong,
    }
    controls = {k: ~v for k, v in masks.items()}
    controls["Breakout"] &= below
    controls["Fade"] &= past
    return masks, controls


def onsets(mask):
    changed = mask & ~mask.shift(1, fill_value=False)
    active = np.zeros_like(mask, dtype=bool)
    last = np.full(mask.shape[1], -21)
    for i, j in zip(*np.nonzero(changed.to_numpy()), strict=True):
        if i - last[j] >= 21:
            active[i, j] = True
            last[j] = i
    return pd.DataFrame(active, index=mask.index, columns=mask.columns)


def signals(c, mapping):
    stocks = sorted(mapping)
    funds = [mapping[s] for s in stocks]
    stock = c[stocks]
    spy = pd.DataFrame(np.broadcast_to(c.SPY.to_numpy()[:, None], stock.shape), index=c.index, columns=stocks)
    industry = c[funds].set_axis(stocks, axis=1)
    masks, controls = conditions(stock, spy, industry)
    risk = stock.pct_change().rolling(63).std().to_numpy()
    rows = []
    for rule, mask in masks.items():
        fires = onsets(mask)
        ok = (controls[rule] & fires.rolling(21).sum().eq(0)).to_numpy()
        for i, j in zip(*np.nonzero(fires.to_numpy()), strict=True):
            if c.index[i].year < 2016:
                continue
            peers = [k for k, f in enumerate(funds) if f == funds[j] and ok[i, k] and k != j]
            peer = min(peers, key=lambda k: abs(risk[i, k] - risk[i, j])) if peers else None
            rows.append(
                (
                    rule,
                    i,
                    c.index[i].strftime("%Y-%m-%d"),
                    stocks[j],
                    funds[j],
                    stocks[peer] if peer is not None else "",
                )
            )
    return pd.DataFrame(rows, columns=["rule", "i", "date", "stock", "industry", "peer"])


def trade(stock, base, fade, bp):
    c = bp / 10000
    buy, hold = (base, stock) if fade else (stock, base)
    net = buy * (1 - c) / (1 + c) - 1
    return net, net - (hold - 1)


def outcomes(c, o, alerts, h):
    prices, opens = c.to_numpy(), o.to_numpy()
    pos = {s: i for i, s in enumerate(c)}
    rows = []
    for t in alerts.itertuples():
        if t.i + h >= len(c):
            continue
        a, b = t.i + 1, t.i + h
        growth = prices[b] / opens[a]
        fade = t.rule == "Fade"
        spy, ind = growth[pos["SPY"]], growth[pos[t.industry]]
        base = spy if t.rule == "Market" else ind

        def evaluate(symbol, growth=growth, base=base, fade=fade, a=a, b=b, t=t):
            j = pos[symbol]
            net, gap = trade(growth[j], base, fade, 10)
            hits = prices[a : b + 1, j] > prices[t.i - 63 : t.i, j].max()
            return net, gap, int(hits.argmax() + 1) if hits.any() else 0

        j = pos[t.stock]
        buy = pos[t.industry] if fade else j
        net, gap, lead = evaluate(t.stock)
        peer_gap, peer_lead = evaluate(t.peer)[1:] if t.peer else (np.nan, np.nan)
        worst = min(0.0, net, (prices[a : b + 1, buy] / opens[a, buy] / 1.001 - 1).min())
        rows.append(
            (
                t.rule,
                h,
                t.date,
                t.stock,
                t.industry,
                t.peer,
                str(c.index[a].date()),
                str(c.index[b].date()),
                growth[j] - 1,
                spy - 1,
                ind - 1,
                net,
                gap,
                worst,
                lead,
                peer_gap,
                peer_lead,
                trade(growth[j], base, fade, 0)[1],
                trade(growth[j], base, fade, 25)[1],
            )
        )
    return pd.DataFrame(
        rows,
        columns=[
            "rule",
            "h",
            "date",
            "stock",
            "industry",
            "peer",
            "entry",
            "exit",
            "asset",
            "spy",
            "fund",
            "net",
            "gap",
            "worst",
            "lead",
            "peer_gap",
            "peer_lead",
            "free",
            "high",
        ],
    )


def bands(t, months):
    m = t.groupby(t.date.str[:7]).gap.agg(["sum", "count"]).reindex(months, fill_value=0)
    n = len(m)
    starts = np.random.default_rng(606).integers(n, size=(10000, (n + 5) // 6))
    idx = ((starts[:, :, None] + np.arange(6)) % n).reshape(10000, -1)[:, :n]
    counts = m["count"].to_numpy()[idx].sum(axis=1)
    require(counts.min() > 0, "Missing resample")
    avg = m["sum"].to_numpy()[idx].sum(axis=1) / counts
    return {"ci95": np.quantile(avg, [0.025, 0.975]).tolist(), "adjusted": np.quantile(avg, [0.005, 0.995]).tolist()}


def mean(x):
    return float(x.mean()) if len(x) else None


def summary(t, months):
    pair = t[t.peer_gap.notna()]
    years = t.date.str[:4].astype(int)
    periods = []
    for start, end in [(2016, 2018), (2019, 2021), (2022, 2024), (2025, 2026)]:
        g = t.loc[years.between(start, end), "gap"]
        periods.append({"start": start, "n": len(g), "gap": mean(g)})
    s = {
        "n": len(t),
        "months": t.date.str[:7].nunique(),
        "stocks": t.stock.nunique(),
        "gap": mean(t.gap),
        "ahead": mean(t.gap > 0),
        "positive": mean(t.net > 0),
        "net": mean(t.net),
        "median": float(t.net.median()),
        "win": mean(t.net[t.net > 0]),
        "loss": mean(t.net[t.net < 0]),
        "worst": float(t.net.min()),
        "median_adverse": float(t.worst.median()),
        "worst_adverse": float(t.worst.min()),
        "zero_cost": mean(t.free),
        "high_cost": mean(t.high),
        "trimmed": mean(t.gap.sort_values().iloc[:-5]),
        "stock_spy": mean(t.asset - t.spy),
        "stock_industry": mean(t.asset - t.fund),
        "industry_spy": mean(t.fund - t.spy),
        "matched": len(pair),
        "pair_gap": mean(pair.gap - pair.peer_gap),
        "periods": periods,
        **bands(t, months),
    }
    rule = t.rule.iloc[0]
    if rule == "Breakout":
        s["confirmation"] = {
            "rate": mean(t.lead > 0),
            "median_sessions": float(t.lead[t.lead > 0].median()),
            "matched_rate": mean(pair.lead > 0),
            "control_rate": mean(pair.peer_lead > 0),
        }
    if rule == "Fade":
        s["exit"] = {
            "avoided_loss": int(((t.asset < 0) & (t.net >= 0)).sum()),
            "softened_loss": int(((t.asset < 0) & (t.net < 0) & (t.gap > 0)).sum()),
            "missed_upside": int(((t.asset > 0) & (t.gap < 0)).sum()),
            "rebounded": mean(t.asset > 0),
            "mean_avoided": mean(t.gap[(t.asset < 0) & (t.gap > 0)]),
            "mean_missed": mean(-t.gap[(t.asset > 0) & (t.gap < 0)]),
        }
    return s


def decision(s):
    if s["n"] < 100 or s["stocks"] < 20 or s["months"] < 60 or min(p["n"] for p in s["periods"]) < 10:
        return "INCONCLUSIVE"
    if s["adjusted"][1] < 0.005:
        return "REJECTED_FOR_MINIMUM"
    if (
        s["gap"] >= 0.005
        and s["adjusted"][0] > 0
        and sum(p["gap"] > 0 for p in s["periods"]) >= 3
        and s["high_cost"] > 0
        and (s["pair_gap"] or 0) > 0
    ):
        return "RESEARCH_LEAD"
    return "INCONCLUSIVE"


def main():
    c, o, mapping = inputs()
    a = signals(c, mapping)
    reports = {}
    ledger = []
    for h in [21, 63]:
        e = outcomes(c, o, a, h)
        ledger.append(e)
        months = pd.period_range("2016-01", c.index[-1 - h], freq="M").astype(str)
        for rule in RULES:
            s = summary(e[e.rule == rule], months)
            s["pending"] = int((a.rule == rule).sum()) - s["n"]
            if h == 21:
                s["decision"] = decision(s)
            reports.setdefault(rule, {})[str(h)] = s
    files = {"signals": a, "events": pd.concat(ledger)}
    text = {k: f.to_csv(index=False, float_format="%.12g") for k, f in files.items()}
    result = {
        "study": "RS-06",
        "evaluated_holdout": False,
        "plan_sha256": digest(PLAN),
        "engine_sha256": digest(Path(__file__)),
        "end": str(c.index[-1].date()),
        "audits": {k: hashlib.sha256(v.encode()).hexdigest() for k, v in text.items()},
        "rules": reports,
    }
    saved = json.dumps(result, allow_nan=False, indent=2) + "\n"
    if RESULT.exists():
        require(RESULT.read_text() == saved, "Changed RS-06. Preserve original.")
        print("Exact RS-06 replay")
    else:
        with RESULT.open("x") as out:
            out.write(saved)
    AUDIT.mkdir(exist_ok=True)
    for k, v in text.items():
        (AUDIT / (k + ".csv")).write_text(v)
    for rule, r in reports.items():
        s = r["21"]
        print(rule, s["decision"], s["n"], s["gap"], s["adjusted"], s["pair_gap"])


if __name__ == "__main__":
    main()
