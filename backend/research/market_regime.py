"""Phase 3A. Fixed market evidence and walk-forward diagnostics, no production signals."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
from pathlib import Path

import numpy as np
import pandas as pd

from backend.research import registry

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent / ".cache"
PROTOCOL = HERE / "registry/MARKET_3A_01.md"
MANIFEST = "980c638cc653eb105360dcd42f0b618480d7252c1eab5e66ded673ac47fa238c"
DISCOVERY = (2006, 2012)
BLOCKS = [(2013, 2016), (2017, 2020), (2021, 2023), (2024, 2026)]
HORIZONS = (20, 63, 252)
MARKET = ("SPY", "QQQ", "IWM")


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def prices(path, expected):
    raw = path.read_bytes()
    if digest(raw) != expected:
        raise ValueError(f"Unexpected input hash for {path.name}")
    rows = pd.DataFrame(json.loads(raw))
    rows.index = pd.to_datetime(rows.date.str[:10])
    out = rows[["adjOpen", "adjClose"]].astype(float)
    if not (
        out.index.is_monotonic_increasing
        and out.index.is_unique
        and np.isfinite(out).all().all()
        and (out > 0).all().all()
    ):
        raise ValueError(f"Invalid dates or prices in {path.name}")
    return out


def sources(inventory, discovery):
    if digest(inventory.read_bytes()) != MANIFEST:
        raise ValueError("Unknown inventory. Register new input versions separately.")
    rows = pd.read_csv(inventory).set_index("ticker")
    split = registry.load_universe_splits()
    names = list(MARKET) if discovery else sorted(split["dev"])
    if set(names) & set(split["holdout"]) or len(set(names)) != (3 if discovery else 90):
        raise ValueError("Unsafe split")
    cohort, folder = ("discovery", "hist20y") if discovery else ("development", "benchmark20y")
    if not rows.loc[names, "cohort"].eq(cohort).all():
        raise ValueError("Inventory split mismatch")
    return {t: (CACHE / folder / f"{t}.json", rows.at[t, "sha256"]) for t in names}


def flag(expr, *inputs):
    valid = pd.concat(inputs, axis=1).notna().all(axis=1)
    return expr.astype(float).where(valid)


def evidence(spy, qqq, iwm):
    """Only inputs available at a session's close are used here."""
    c = spy.adjClose
    f = pd.DataFrame(index=c.index)
    for h in HORIZONS:
        ret = c.pct_change(h, fill_method=None)
        ma = c.rolling(h).mean()
        f[f"ret{h}"] = 100 * ret
        f[f"trend{h}"] = flag((ret > 0) & (c > ma), ma, ret) - flag((ret < 0) & (c < ma), ma, ret)
    v = np.log(c).diff().rolling(20).std() * np.sqrt(252) * 100
    cutoff = v.shift().rolling(252).quantile(0.75)
    f["vol20"], f["cutoff"] = v, cutoff
    f["elevated"] = flag(v > cutoff, v, cutoff)
    sma50, sma200 = c.rolling(50).mean(), c.rolling(200).mean()
    f["below200"] = flag(c < sma200, c, sma200)
    f["cross_down"] = flag(sma50 <= sma200, sma50, sma200)
    f["falling50"] = flag(sma50.diff(20) < 0, sma50.diff(20))
    dd = c / c.rolling(63).max() - 1
    f["drawdown"] = flag(dd <= -0.05, dd)
    for t, other in [("IWM", iwm), ("QQQ", qqq)]:
        spread = 100 * other.adjClose.reindex(c.index).pct_change(63, fill_method=None) - f.ret63
        f[t + "_lag"] = flag(spread < 0, spread)
    return f


def breadth(panel):
    avg = panel.rolling(50).mean()
    eligible = avg.notna().sum(axis=1)
    share = panel.gt(avg).sum(axis=1) / eligible.where(eligible >= 50)
    return flag(share < 0.5, share), eligible, share


def outcomes(spy, h):
    # Entry at t+1 open. The last eligible close is t+h, including the entry session.
    entry = spy.adjOpen.shift(-1)
    trough = spy.adjClose.rolling(h).min().shift(-h)
    return pd.DataFrame(
        {"forward": 100 * (spy.adjClose.shift(-h) / entry - 1), "loss": flag(trough <= 0.95 * entry, entry, trough)}
    )


def sample(spy, features, years, h):
    start, end = years
    bars = spy.loc[str(start) : str(end)]
    return features.loc[bars.index].join(outcomes(bars, h)).dropna(subset=["forward", "loss"])


def stats(a):
    return (
        {
            "n": len(a),
            "event_pct": 100 * a.loss.mean(),
            "mean_pct": a.forward.mean(),
            "median_pct": a.forward.median(),
            "win_pct": 100 * (a.forward > 0).mean(),
        }
        if len(a)
        else {"n": 0}
    )


def gap(a, b, key):
    return float(a[key] - b[key]) if a["n"] and b["n"] else None


def contrast(df, key, trend=False):
    high = stats(df[df[key] == 1])
    low = stats(df[df[key] == (-1 if trend else 0)])
    result = {"on": high, "off": low, "risk_gap": gap(high, low, "event_pct"), "return_gap": gap(high, low, "mean_pct")}
    if trend:
        result["mixed"] = stats(df[df[key] == 0])
    return result


def interval(frames, key, h, trend=False):
    """Resample calendar dates jointly, retaining mixed days in each block."""
    rng = np.random.default_rng(3101)
    draws = 5000
    totals = np.zeros((draws, 4))
    length = max(63, h)
    for df in frames:
        y = df.forward.to_numpy() if trend else 100 * df.loss.to_numpy()
        a = (df[key] == 1).to_numpy()
        b = (df[key] == (-1 if trend else 0)).to_numpy()
        m = np.column_stack([a * y, a, b * y, b])
        n = len(m)
        block = min(n, length)
        if not block:
            raise ValueError("Empty validation period")
        prefix = np.vstack([np.zeros(4), np.cumsum(np.vstack([m, m[:block]]), axis=0)])
        for i in range(0, n, block):
            j = rng.integers(0, n, size=draws)
            totals += prefix[j + min(block, n - i)] - prefix[j]
    ok = (totals[:, 1] > 0) & (totals[:, 3] > 0)
    t = totals[ok]
    values = t[:, 0] / t[:, 1] - t[:, 2] / t[:, 3]
    return {
        "ci95": np.quantile(values, [0.025, 0.975]).tolist() if len(values) else [None, None],
        "undefined": int((~ok).sum()),
        "block": length,
    }


def score(spy, features, blocks):
    result = {}
    for h in HORIZONS:
        key = f"trend{h}"
        frames = [sample(spy, features, b, h).dropna(subset=[key, "elevated"]) for b in blocks]
        df = pd.concat(frames)
        result[key] = {
            **contrast(df, key, True),
            **interval(frames, key, h, True),
            "nonoverlap_slots": sum((len(f) + h - 1) // h for f in frames),
            "periods": {str(b[0]): contrast(f, key, True) for b, f in zip(blocks, frames)},
        }
        if h != 20:
            continue
        result["risk"] = {
            **contrast(df, "elevated"),
            **interval(frames, "elevated", 20),
            "periods": {str(b[0]): contrast(f, "elevated") for b, f in zip(blocks, frames)},
            "above200": contrast(df[df.below200 == 0], "elevated"),
            "below200": contrast(df[df.below200 == 1], "elevated"),
        }
        flags = ["elevated", "below200", "cross_down", "falling50", "drawdown", "IWM_lag", "QQQ_lag"]
        if "narrow" in df:
            flags.append("narrow")
        valid = df.dropna(subset=flags)
        result["screen"] = {k: contrast(valid, k) for k in flags}
        result["correlations"] = valid[flags].corr().to_dict()
    return result


def simulate(returns, weights, bps):
    """Daily rebalance at the open. Pay on turnover, including the final sale."""
    rate = bps / 10000
    wealth = 1.0
    stock = 0.0
    path = [wealth]
    turnover = 0.0
    for r, w in zip(returns, weights, strict=True):
        # Target fraction is measured after the fee.
        side = 1 if w * wealth > stock else -1
        trade = (w * wealth - stock) / (1 + side * w * rate)
        turnover += abs(trade) / wealth
        stock += trade
        wealth += stock * r - abs(trade) * rate
        stock *= 1 + r
        path.append(wealth)
    turnover += stock / wealth
    path[-1] -= stock * rate
    p = np.array(path)
    years = len(weights) / 252
    return {
        "cagr_pct": 100 * (p[-1] ** (1 / years) - 1),
        "max_dd_pct": 100 * (p / np.maximum.accumulate(p) - 1).min(),
        "vol_pct": 100 * np.std(p[1:] / p[:-1] - 1, ddof=1) * np.sqrt(252),
        "exposure_pct": 100 * np.mean(weights),
        "one_way_turnover_per_year": turnover / years,
    }


def portfolio(spy, features):
    # Decision on first development close. End at the last available open.
    p = spy.loc["2013":].adjOpen
    returns = (p.shift(-2) / p.shift(-1) - 1).iloc[:-2]
    risk = features.elevated.loc[returns.index]
    if risk.isna().any():
        raise ValueError("No risk flag for allocation")
    weights = 1 - 0.5 * risk.to_numpy()
    cases = {"full": np.ones_like(weights), "matched": np.full_like(weights, weights.mean()), "rule": weights}
    return {str(cost): {k: simulate(returns, w, cost) for k, w in cases.items()} for cost in [5, 10]}


def verdict(discovery, risk):
    if discovery["risk_gap"] is None or discovery["risk_gap"] <= 0:
        return "DISCOVERY_REJECTED"
    if min(risk["on"]["n"], risk["off"]["n"]) < 200 or risk["ci95"][0] is None:
        return "INCONCLUSIVE"
    passed = sum(1 for r in risk["periods"].values() if r["risk_gap"] is not None and r["risk_gap"] > 0)
    if risk["risk_gap"] >= 5 and passed >= 3 and risk["ci95"][0] > 0:
        return "RISK_ANNOTATION_CANDIDATE"
    return "DID_NOT_PASS"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("inventory", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--stage", choices=["discovery", "development"], required=True)
    ap.add_argument("--tapes", type=Path, help="Trusted locally generated Round 1 tapes")
    args = ap.parse_args()
    market = sources(args.inventory, True)
    spy, qqq, iwm = [prices(*market[k]) for k in MARKET]
    if not (spy.index.equals(qqq.index) and spy.index.equals(iwm.index)):
        raise ValueError("Reference calendar mismatch")
    development = args.stage == "development"
    if not development:
        spy, qqq, iwm = [x.loc[:"2012"] for x in [spy, qqq, iwm]]
    f = evidence(spy, qqq, iwm)
    paths = [
        PROTOCOL,
        HERE / "market_regime.py",
        HERE / "market_package.py",
        HERE / "challenger_lab.py",
        HERE / "registry.py",
        HERE / "ew_benchmark_lab.py",
        HERE.parent / "resample.py",
        HERE.parent / "fetch_tiingo.py",
        registry.CHAMPIONS_PATH,
        registry.UNIVERSE_PATH,
    ]
    hashes = {p.name: digest(p.read_bytes()) for p in paths}
    identity = {
        "files": hashes,
        "inventory": MANIFEST,
        "seed": 3101,
        "python": platform.python_version(),
        "pandas": pd.__version__,
        "numpy": np.__version__,
    }
    if development:
        dev = sources(args.inventory, False)
        if not args.tapes:
            ap.error("Development requires --tapes")
        identity["tapes"] = digest("".join(digest((args.tapes / (t + ".pkl")).read_bytes()) for t in dev).encode())
    run_id = digest(json.dumps(identity, sort_keys=True).encode())[:16]
    dest = args.output / (args.stage + "-" + run_id + ".json")
    if dest.exists():
        print("Existing result", dest)
        return
    result = {"id": run_id, "stage": args.stage, "inputs": identity, "through": str(spy.index[-1].date())}
    if development:
        prior = identity.copy()
        del prior["tapes"]
        key = digest(json.dumps(prior, sort_keys=True).encode())[:16]
        saved = json.loads((args.output / ("discovery-" + key + ".json")).read_text())
        if saved["stage"] != "discovery" or saved["id"] != key or saved["inputs"] != prior:
            raise ValueError("Discovery run mismatch")
        result["discovery"] = key
        excluded = set(json.loads(registry.UNIVERSE_PATH.read_text())["buckets"][0]["tickers"])
        panel = pd.DataFrame({t: prices(*src).adjClose for t, src in dev.items() if t not in excluded}, index=spy.index)
        f["narrow"], count, share = breadth(panel)
        result["breadth"] = {
            "panel": len(panel.columns),
            "eligible_min": int(count.loc["2013":].min()),
            "eligible_last": int(count.iloc[-1]),
            "share_last": share.iloc[-1],
        }
        result["allocation"] = portfolio(spy, f)
        from backend.research.market_package import diagnostic

        result["package"] = diagnostic(dev, args.tapes, f)
    result["evidence"] = score(spy, f, BLOCKS if development else [DISCOVERY])
    if development:
        result["verdict"] = verdict(saved["evidence"]["risk"], result["evidence"]["risk"])
        result["latest"] = f.tail(2).to_dict(orient="records")
        result["previous_date"] = str(f.index[-2].date())
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("x") as stream:
        json.dump(result, stream, allow_nan=False, indent=2, default=lambda n: n.item())
    print(dest, result.get("verdict"), result["evidence"]["risk"])


if __name__ == "__main__":
    main()
