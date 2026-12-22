"""RS-05. Fresh crossing event and funded portfolio tests, research only."""

import hashlib
import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from . import rank_drivers as drivers
from .industry_rotation import require

rs = drivers.rs
PLAN = rs.REG / "RS-05.plan.json"
RESULT = rs.REG / "RS-05.result.json"
AUDIT = rs.CACHE / "rs05"
HORIZONS = (1, 3, 6)


def early_prices():
    with zipfile.ZipFile(rs.CACHE / "batch/ff.zip") as z:
        raw = z.read(z.namelist()[0]).decode("latin1").replace("\r", "")
    block = raw.split("Average Value Weighted Returns -- Daily")[1].strip().split("\n\n")[0]
    r = pd.read_csv(io.StringIO(block), index_col=0)
    r.index = pd.to_datetime(r.index.astype(str), format="%Y%m%d")
    r = r.loc["1946":"1969"].sort_index(axis=1)
    base = r.loc["1946"]
    r = r.loc[:, (base > -99).all()]
    require(r.shape[1] == 43 and (r > -99).all().all(), "Early industry history")
    return (1 + r / 100).cumprod()


def panels():
    p, v, _, _ = rs.etf.load()
    yield "ETF", p, v
    yield "Historical", early_prices(), None
    yield "Bridge", rs.pilot.industry("Value").loc["1978-12":"2016-01"], None


def formation(p, v):
    r, _ = rs.monthly(p, v)
    n = len(r.columns)
    top, half = round(n / 5), n // 2
    risk = (r > top) & (r <= half) & (r.shift() > half) & r.shift(2).notna()
    month = p.loc[~p.index.to_period("M").duplicated(keep="last")]
    if v is not None:
        month = month.where(v.loc[month.index] > 0)
    a, b, c, d = [month.shift(k).loc[r.index] for k in [12, 11, 1, 0]]
    valid = (a * b * c * d).notna()

    def rank(x):
        return x.where(valid).rank(axis=1, ascending=False, method="first")

    keep = risk & (rank(c / a) == r.shift()) & (rank(d / b) == r)
    # New contribution minus expiry contribution equals B minus C in RS-04.
    ret = (d / c - 1).where(valid)
    peers = ret.rsub(ret.sum(axis=1), axis=0).div(ret.count(axis=1) - 1, axis=0)
    fresh = keep & (rank(c / b) > rank(d / a)) & (ret > 0) & (ret > peers)
    if n in (18, 49):
        prior = drivers.drivers(p, v, r, n == 49)
        for mask, rule in [(fresh, prior.group == "Fresh"), (keep, prior.group != "Unmatched")]:
            require(
                list(zip(*np.nonzero(mask.to_numpy()), strict=True))
                == list(zip(prior.i[rule], prior.j[rule], strict=True)),
                "RS-04 drift",
            )
    signals = r.iloc[2:]
    fills = p.index.get_indexer(signals.index) + 1
    require(np.all(fills > 0) and fills[-1] < len(p) and (p > 0).all().all(), "Calendar")
    flags = {"Fresh": fresh.iloc[2:].to_numpy(), "Other": (keep & ~fresh).iloc[2:].to_numpy()}
    eligible = signals.notna().to_numpy()
    passive = eligible / eligible.sum(axis=1)[:, None]
    weights = {"Passive": passive}
    for name, flag in flags.items():
        count = flag.sum(axis=1)[:, None]
        weights[name] = np.where(count > 0, flag / np.maximum(count, 1), passive)
    return signals, fills, flags, weights


def drawdown(values):
    return float((values / np.maximum.accumulate(values) - 1).min())


def resize(book, weights, c):
    """Net existing holdings inside a renewing account, then pay friction."""
    total = book.sum()
    invest = total
    for _ in range(8):
        invest = total - c * np.abs(invest * weights - book).sum()
    new = invest * weights
    traded = np.abs(new - book).sum()
    require(abs(new.sum() + c * traded - total) < 1e-10 * total, "Capital mismatch")
    return new, traded


def simulate(x, fill, weights, passive, h, bp):
    """One account per monthly offset. NAV observed before renewal, after final exit."""
    n = len(fill) - 1
    c = bp / 10000
    book = np.tile(passive[0] / h / (1 + c), (h, 1))
    active = np.zeros(h, dtype=bool)
    curve = [1.0]
    daily = [1.0]
    trades = []
    active_capital = []
    for i in range(n):
        j = i % h
        if i == 0:
            book[0] = weights[0] / h / (1 + c)
            traded = book.sum()
        else:
            book[j], traded = resize(book[j], weights[i], c)
        active[j] = not np.array_equal(weights[i], passive[i])
        active_capital.append(book[active].sum() / book.sum())
        rel = x[fill[i] : fill[i + 1] + 1] / x[fill[i]]
        path = rel @ book.sum(axis=0)
        daily.extend(path)
        book *= rel[-1]
        if i == n - 1:
            traded += book.sum()
            book *= 1 - c
            daily.append(book.sum())
        curve.append(book.sum())
        trades.append(traded / curve[-2])
    ret = np.array(curve[1:]) / curve[:-1] - 1
    metrics = {
        "cagr": float(curve[-1] ** (12 / n) - 1),
        "end": float(curve[-1]),
        "daily_dd": drawdown(np.array(daily)),
        "vol": float(np.std(ret, ddof=int(len(ret) > 1)) * np.sqrt(12)),
        "traded_monthly": float(np.mean(trades)),
        "active_months": int(np.count_nonzero(active_capital)),
        "mean_active": float(np.mean(active_capital)),
        "positive": float(np.mean(ret > 0)),
    }
    return metrics, ret


def bounds(values, counts=None):
    n = len(values)
    starts = np.random.default_rng(605).integers(n, size=(10000, (n + 5) // 6))
    idx = ((starts[:, :, None] + np.arange(6)) % n).reshape(10000, -1)[:, :n]
    if counts is None:
        avg = values[idx].mean(axis=1)
    else:
        den = counts[idx].sum(axis=1)
        avg = values[idx].sum(axis=1)[den > 0] / den[den > 0]
    return np.quantile(avg, [0.025, 0.975]).tolist()


def events(p, signals, fills, flags, passive, h):
    x = p.to_numpy()
    records = []
    for name, mask in flags.items():
        for i, j in zip(*np.nonzero(mask[:-h]), strict=True):
            block = x[fills[i] : fills[i + h] + 1]
            path = block[:, j] / block[0, j] / 1.001
            path[-1] *= 0.999
            base = (block[-1] / block[0]) @ passive[i]
            records.append(
                (
                    i,
                    signals.index[i].date().isoformat(),
                    signals.columns[j],
                    int(signals.iat[i, j]),
                    name,
                    path[-1] - 1,
                    base - 1,
                    path[-1] - base,
                    min(0.0, path.min() - 1),
                    drawdown(np.r_[1.0, path]),
                )
            )
    return pd.DataFrame(
        records, columns=["i", "date", "symbol", "rank", "kind", "net", "basket", "gap", "excursion", "dd"]
    )


def average(a):
    return float(a.mean()) if len(a) else None


def describe(a):
    win, loss = a.net[a.net > 0], a.net[a.net < 0]
    return {
        "n": len(a),
        "positive": float((a.net > 0).mean()),
        "gain": average(win),
        "loss": average(loss),
        "payoff": float(-win.mean() / loss.mean()) if len(win) and len(loss) else None,
        "mean": average(a.net),
        "median": float(a.net.median()),
        "worst": float(a.net.min()),
        "worst_excursion": float(a.excursion.min()),
        "median_excursion": float(a.excursion.median()),
        "worst_dd": float(a.dd.min()),
        "excess": average(a.gap),
        "ahead": float((a.gap > 0).mean()),
        "wins_in_loss": int(((a.gap > 0) & (a.net < 0)).sum()),
        "trimmed": average(a.gap.sort_values().iloc[:-5]),
    }


def comparison(e, n):
    fresh = e[e.kind == "Fresh"]
    series = fresh.groupby("i").gap.agg(["sum", "count"]).reindex(range(n), fill_value=0)
    # Exact rank fixed effects on net excess vs the same passive alternative.
    label = e.kind.eq("Fresh").astype(float)
    residual = label - label.groupby(e["rank"]).transform("mean")
    return {
        "fresh": describe(fresh),
        "other": describe(e[e.kind == "Other"]),
        "rank_gap": float((residual * e.gap).sum() / (residual**2).sum()),
        "interval": bounds(series["sum"].to_numpy(), series["count"].to_numpy()),
    }


def monthly_counts(gap_bp):
    # Sub-picopercent return differences from identical holdings are ties.
    return {"ahead": float((gap_bp > 1e-8).mean()), "tied": float((np.abs(gap_bp) <= 1e-8).mean())}


def study(name, p, v):
    signals, fill, flags, w = formation(p, v)
    n = len(fill) - 1
    result = {
        "industries": list(p),
        "months": n,
        "first_signal": str(signals.index[0].date()),
        "first_fill": str(p.index[fill[0]].date()),
        "end": str(p.index[fill[-1]].date()),
        "horizons": {},
    }
    ledger = []
    monthly = []
    for h in HORIZONS:
        e = events(p, signals, fill, flags, w["Passive"], h)
        ledger.append(e.assign(panel=name, h=h))
        score = {"events": comparison(e, n - h + 1), "common": comparison(e[e.i <= n - 6], n - 5), "costs": {}}
        for bp in (0, 10, 25):
            m, ret = {}, {}
            for key in w:
                m[key], ret[key] = simulate(p.to_numpy(), fill, w[key], w["Passive"], h, bp)
            gap = 10000 * (ret["Fresh"] - ret["Passive"])
            m.update(
                gap_bp=average(gap),
                **monthly_counts(gap),
                vs_other_bp=average(10000 * (ret["Fresh"] - ret["Other"])),
            )
            if bp == 10:
                m["interval_bp"] = bounds(gap)
                monthly.append(pd.DataFrame(ret).assign(h=h, panel=name, date=p.index[fill[1:]].strftime("%Y-%m-%d")))
            score["costs"][str(bp)] = m
        result["horizons"][str(h)] = score
    return result, pd.concat(ledger), pd.concat(monthly)


def verdict(results):
    tests = [results[k]["horizons"]["3"] for k in ("ETF", "Historical")]
    if any(results[k]["months"] < 120 for k in ("ETF", "Historical")) or any(
        t["events"]["fresh"]["n"] < 40 for t in tests
    ):
        return "INCONCLUSIVE"
    primary = [t["costs"]["10"] for t in tests]
    if any(m["interval_bp"][1] < 10 for m in primary):
        return "REJECTED_FOR_COMMON_MINIMUM"
    if all(
        m["gap_bp"] >= 10 and m["interval_bp"][0] > 0 and m["Fresh"]["daily_dd"] >= m["Passive"]["daily_dd"] - 0.05
        for m in primary
    ) and all(t["costs"]["25"]["gap_bp"] > 0 for t in tests):
        return "RESEARCH_CANDIDATE"
    return "INCONCLUSIVE"


def main():
    for file, sha in json.loads(PLAN.read_bytes())["source_hashes"].items():
        require(rs.digest(rs.ROOT / file) == sha, "Restore " + file)
    results = {}
    events_all = []
    curves = []
    for key, p, v in panels():
        score, e, monthly = study(key, p, v)
        results[key] = score
        events_all.append(e)
        curves.append(monthly)
    old = results["ETF"]["horizons"]["3"]["events"]["fresh"]
    require(old["n"] == 55 and abs(old["excess"] - 0.018737051426063329) < 1e-10, "RS-04 event check")
    audits = {
        k: pd.concat(x).to_csv(index=False, float_format="%.12g")
        for k, x in [("events", events_all), ("monthly", curves)]
    }
    doc = {
        "study": "RS-05",
        "plan_sha256": rs.digest(PLAN),
        "engine_sha256": rs.digest(Path(__file__)),
        "audits": {k: hashlib.sha256(x.encode()).hexdigest() for k, x in audits.items()},
        "evaluated_holdout": False,
        "decision": verdict(results),
        "panels": results,
    }
    text = json.dumps(doc, indent=2, allow_nan=False) + "\n"
    if RESULT.exists():
        require(RESULT.read_text() == text, "RS-05 changed. Preserve result.")
        print("Exact RS-05 replay")
    else:
        with RESULT.open("x") as f:
            f.write(text)
    AUDIT.mkdir(exist_ok=True)
    for k, x in audits.items():
        (AUDIT / (k + ".csv")).write_text(x)
    print(doc["decision"])
    for k, s in results.items():
        for h, t in s["horizons"].items():
            m = t["costs"]["10"]
            print(k, h, t["events"]["fresh"]["n"], m["gap_bp"], m["interval_bp"])


if __name__ == "__main__":
    main()
