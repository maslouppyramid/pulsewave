"""RS-07 to RS-09 event tests. Development only, no production imports beyond the frozen pilot."""

import json
from functools import lru_cache

import numpy as np
import pandas as pd

from . import stock_strength as base
from .industry_rotation import require
from .relative_strength_study import CACHE, REG

PLAN = REG / "RS-07-09.plan.json"
AUDIT = CACHE / "rs07-09"


def panels():
    c, o, m = base.inputs()
    early = json.loads(PLAN.read_bytes())["early"]
    require(set(early) <= set(m), "Early selection")
    fields = {}
    for s in ["SPY", *sorted(m)]:
        path = CACHE / ("hist20y" if s == "SPY" else "benchmark20y") / (s + ".json")
        frame = pd.DataFrame(json.loads(path.read_bytes()))
        frame.index = pd.to_datetime(frame.date.str[:10])
        fields[s] = frame[["adjClose", "adjOpen", "adjVolume"]]

    def get(ix, names, col):
        v = pd.DataFrame({s: fields[s][col].reindex(ix) for s in names})
        require(np.isfinite(v).all().all() and (v > 0).all().all(), "Coverage")
        return v

    ix = fields["SPY"].loc["2006":"2014"].index
    yield (
        "early",
        get(ix, early + ["SPY"], "adjClose"),
        get(ix, early + ["SPY"], "adjOpen"),
        get(ix, early, "adjVolume"),
        None,
    )
    yield "main", c, o, get(c.index, sorted(m), "adjVolume"), m


def levels(p, k):
    high = p.shift().rolling(k).max()

    def approach(a, b):
        return (p.shift() < high * a) & (p >= high * a) & (p <= high * b if b == 1 else p < high * b)

    return high, {"near": approach(0.98, 1), "far": approach(0.95, 0.98), "break": p > high}


def flags(p, vol, spy, industry):
    def new_high(x):
        return x > x.shift().rolling(63).max()

    out = {
        "market": new_high(p.div(spy, axis=0)),
        "volume": vol >= 1.5 * vol.shift().rolling(20).median(),
        "trend": p > p.rolling(200).mean(),
    }
    if industry is not None:
        out["industry"] = new_high(p / industry)
        out["both"] = out["industry"] & out["volume"]
        market = spy.pct_change(63)
        out["laggard"] = (
            industry.pct_change(63).gt(market, axis=0)
            & (p.pct_change(21) < industry.pct_change(21))
            & (p.pct_change(63) < industry.pct_change(63))
        )
        out["resilient"] = (
            (p.pct_change(21) < 0)
            & (p.pct_change(21) > industry.pct_change(21))
            & p.pct_change(21).gt(spy.pct_change(21), axis=0)
        )
    return out


def net(gross, bp):
    return gross * (10000 - bp) / (10000 + bp) - 1


def timing(x, opening, spy, so, i, j, delay):
    # The SPY leg ends at the same open at which the stock leg begins.
    triggered = delay > 0
    start = i + delay + 1
    ref = spy[i + 42] / so[i + 1]
    direct = net(x[i + 42, j] / opening[i + 1, j], 10)
    wait = np.where(triggered, so[start] / so[i + 1] * (1 + net(x[i + 42, j] / opening[start, j], 10)), ref) - 1
    return direct - (ref - 1), wait - (ref - 1)


def ledger(c, o, v, mapping):
    p = c[list(v)]
    x = p.to_numpy()
    op = o[list(v)].to_numpy()
    spy, so = c.SPY.to_numpy(), o.SPY.to_numpy()
    fund = None
    if mapping:
        names = [mapping[s] for s in v]
        fund = c[names].set_axis(v.columns, axis=1)
        fo = o[names].to_numpy()
    filters = flags(p, v, c.SPY, fund)
    risk = p.pct_change().rolling(63).std()
    rows = []
    pending = {}
    for k in [20, 63, 126, 252]:
        top, sets = levels(p, k)
        if k == 63 and mapping:
            sets.update({name: filters[name] for name in ("laggard", "resilient")})
        for kind, mask in sets.items():
            i, j = np.nonzero(base.onsets(mask).to_numpy())
            use = p.index.year[i] > p.index[0].year
            i, j = i[use], j[use]
            for h in [21, 63] if kind == "break" else [21]:
                pending[f"{kind}_{k}_{h}"] = int((i + h >= len(p)).sum())
                a, b = i[i + h < len(p)], j[i + h < len(p)]
                barrier = top.to_numpy()[a, b]
                path = x[a[:, None] + np.arange(1, h + 1), b[:, None]]
                entry = op[a + 1, b]
                ref = spy[a + h] / so[a + 1]
                if kind in ["laggard", "resilient"]:
                    ref = fund.to_numpy()[a + h, b] / fo[a + 1, b]
                future = path[:, -1] / entry
                hits = path > barrier[:, None]
                delay = np.where(hits.any(axis=1), hits.argmax(axis=1) + 1, 0)
                bought = path / entry[:, None]
                if kind == "laggard":
                    bought = fund.to_numpy()[a[:, None] + np.arange(1, h + 1), b[:, None]] / fo[a + 1, b, None]
                    ref = future
                gross = bought[:, -1]
                ret = net(gross, 10)
                t = pd.DataFrame(
                    {
                        "date": p.index[a].strftime("%Y-%m-%d"),
                        "stock": p.columns[b],
                        "k": k,
                        "kind": kind,
                        "h": h,
                        "distance": 1 - x[a, b] / barrier,
                        "risk": risk.to_numpy()[a, b],
                        "delay": delay,
                        "false5": ~hits[:, :5].all(axis=1),
                        "held": hits[:, -1],
                        "continuation": path[:, -1] > x[a, b],
                        "stock_ret": future - 1,
                        "net": ret,
                        "gap": ret - (ref - 1),
                        "free": gross - ref,
                        "cost25": net(gross, 25) - (ref - 1),
                        "adverse": np.minimum.reduce([np.zeros(len(a)), ret, bought.min(axis=1) / 1.001 - 1]),
                        "recovered": (path >= x[a - 21, b, None]).any(axis=1),
                    }
                )
                if k == 63:
                    for name, values in filters.items():
                        t[name] = values.to_numpy()[a, b]
                if kind == "near":
                    ok = a + 42 < len(p)
                    direct, wait = timing(x, op, spy, so, a[ok], b[ok], delay[ok])
                    t.loc[ok, "direct"] = direct
                    t.loc[ok, "wait"] = wait
                rows.append(t)
    return pd.concat(rows, ignore_index=True), pending


@lru_cache(maxsize=8)
def weights(n):
    start = np.random.default_rng(607).integers(n, size=(10000, (n + 5) // 6))
    idx = ((start[:, :, None] + np.arange(6)) % n).reshape(10000, -1)[:, :n]
    w = np.zeros((10000, n))
    np.add.at(w, (np.arange(10000)[:, None], idx), 1)
    return w


def bounds(series, months, family=1, ref=None):
    def sample(s):
        g = s.groupby(s.index).agg(["sum", "count"]).reindex(months, fill_value=0)
        totals = weights(len(g)) @ g.to_numpy(dtype=float)
        with np.errstate(invalid="ignore", divide="ignore"):
            return totals[:, 0] / totals[:, 1]

    d = sample(series)
    if ref is not None:
        d = d - sample(ref)
    valid = d[np.isfinite(d)]
    require(len(valid) >= 9500, "Sparse months")
    return {
        "valid": len(valid),
        "ci": np.quantile(valid, [0.025, 0.975]).tolist(),
        "adjusted": np.quantile(valid, [0.025 / family, 1 - 0.025 / family]).tolist(),
    }


def summarize(t):
    return {
        "n": len(t),
        "stocks": int(t.stock.nunique()),
        "months": int(t.index.nunique()),
        "mean": float(t.net.mean()),
        "gain": float(t.net[t.net > 0].mean()),
        "loss": float(t.net[t.net < 0].mean()),
        "positive": float((t.net > 0).mean()),
        "ahead": float((t.gap > 0).mean()),
        "median_fall": float(t.adverse.median()),
        "worst_fall": float(t.adverse.min()),
        "gap": float(t.gap.mean()),
        "free": float(t.free.mean()),
        "cost25": float(t.cost25.mean()),
        "false5": float(t.false5.mean()),
        "held": float(t.held.mean()),
        "continuation": float(t.continuation.mean()),
        "clean": float((~t.false5 & t.held).mean()),
    }


def periods(a, b=None):
    out = []
    for lo, hi in [(2016, 2018), (2019, 2021), (2022, 2024), (2025, 2026)]:

        def score(t, start=lo, end=hi):
            return t.gap[t.index.str[:4].astype(int).to_series(index=t.index).between(start, end).to_numpy()].mean()

        gap = score(a) - (score(b) if b is not None else 0)
        out.append(float(gap) if np.isfinite(gap) else None)
    return out


def near_compare(t):
    t = t.copy()
    t["cell"] = np.clip(np.floor(t.distance * 200), 0, 3) * 3 + np.digitize(t.risk, [0.015, 0.025])
    yes = total = other = 0.0
    n = [0, 0]
    for _, block in t.groupby("cell"):
        flag = block.industry.eq(True)
        a, b = block[flag], block[~flag]
        if not len(a) or not len(b):
            continue
        w = len(a) * len(b) / len(block)
        yes += w * (a.delay > 0).mean()
        other += w * (b.delay > 0).mean()
        total += w
        n[0] += len(a)
        n[1] += len(b)
    return {
        "matched": n,
        "alert": float(yes / total),
        "other": float(other / total),
        "lift": float((yes - other) / total),
    }


def analyze(t, c, mapping):
    t = t.set_index(t.date.str[:7])

    def grid(h):
        return pd.period_range(str(c.index[0].year + 1) + "-01", c.index[-1 - h], freq="M").astype(str)

    result = {}
    for k in (20, 63, 126, 252):
        data = t[t.k == k]
        near = data[data.kind == "near"]
        far = data[data.kind == "far"]
        timed = near.dropna(subset=["wait"])
        a = data[(data.kind == "break") & (data.h == 21)]
        longer = data[(data.kind == "break") & (data.h == 63)]
        record = {
            "near_n": len(near),
            "far_n": len(far),
            "near": float((near.delay > 0).mean()),
            "far": float((far.delay > 0).mean()),
            "delay": float(near.delay[near.delay > 0].median()),
            "timed_n": len(timed),
            "direct": float(timed.direct.mean()),
            "wait": float(timed.wait.mean()),
            "timing": bounds(timed.wait - timed.direct, grid(42)),
            "break21": {**summarize(a), **bounds(a.gap, grid(21), 4)},
            "break63": summarize(longer),
        }
        if mapping:
            record["break21"]["eras"] = periods(a)
        result[str(k)] = record
    a = t[(t.k == 63) & (t.kind == "break") & (t.h == 21)]
    screens = {}
    for key in ["market", "volume", "trend", "industry", "both"] if mapping else ["market", "volume", "trend"]:
        select = a[key].eq(True)
        y, n = a[select], a[~select]
        screens[key] = {
            "yes": summarize(y),
            "no": summarize(n),
            "gap": float(y.gap.mean() - n.gap.mean()),
            "cost25": float(y.cost25.mean() - n.cost25.mean()),
            **bounds(y.gap, grid(21), 5, n.gap),
        }
        if mapping:
            screens[key]["eras"] = periods(y, n)
    extra = {}
    if mapping:
        screens["near"] = near_compare(t[(t.kind == "near") & (t.k == 63)])
        for key in ["volume", "industry"]:
            only = a[a[key].eq(True) & a.both.eq(False)]
            screens[key + "_only"] = {"n": len(only), "gap": float(only.gap.mean())}
        for key in ["laggard", "resilient"]:
            g = t[t.kind == key]
            extra[key] = {
                **{f: v for f, v in summarize(g).items() if f not in ["false5", "held", "continuation", "clean"]},
                "recovered": float(g.recovered.mean()),
                "missed": int(((g.stock_ret > 0) & (g.gap < 0)).sum()),
                **bounds(g.gap, grid(21)),
            }
    return result, screens, extra
