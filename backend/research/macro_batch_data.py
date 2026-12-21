"""Private source adapters for the rank 6–18 screens. Never load the ticker holdout."""

import io
import json
import re
import zipfile
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "backend/.cache/batch"
SPY = DATA.parent / "hist20y/SPY.json"
REG = ROOT / "backend/research/registry/market"
PLAN = REG / "MACRO-BATCH-v1.plan.json"
D = pd.Timestamp
day = pd.Timedelta(days=1)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check_sources(fetch=False):
    plan = json.loads(PLAN.read_text())
    for name, meta in plan["sources"].items():
        f = SPY if name == "SPY" else DATA / name
        if not f.exists() and fetch and name != "SPY":
            import requests

            r = requests.get(meta["url"], timeout=60)
            r.raise_for_status()
            if sha256(r.content).hexdigest() != meta["sha256"]:
                raise ValueError(f"Changed source {name}. Restore private snapshot.")
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(r.content)
        if digest(f) != meta["sha256"]:
            raise ValueError(f"Snapshot mismatch {name}")
    return plan


def table(rows):
    t = pd.DataFrame(rows, columns=["date", "end", "x", "y", "base"]).set_index("date").sort_index()
    assert t.index.is_unique and (t.end > t.index).all()
    return t.dropna(subset=["y"])


def spy():
    p = pd.DataFrame(json.loads(SPY.read_text()))
    p.index = pd.to_datetime(p.date.str[:10])
    assert p.index.is_unique and p.index.is_monotonic_increasing
    for c in ["Open", "High", "Low"]:
        np.testing.assert_allclose(p["adj" + c] / p[c.lower()], p.adjClose / p.close, rtol=1e-8)
    return p


def structure(hi, lo):
    peaks = []
    troughs = []
    out = []
    for i in range(len(hi)):
        if i >= 4:
            j = i - 2
            if hi[j] > max(hi[j - 2], hi[j - 1], hi[j + 1], hi[j + 2]):
                peaks.append(hi[j])
            if lo[j] < min(lo[j - 2], lo[j - 1], lo[j + 1], lo[j + 2]):
                troughs.append(lo[j])
        out.append(
            float(peaks[-1] > peaks[-2] and troughs[-1] > troughs[-2]) if min(len(peaks), len(troughs)) >= 2 else np.nan
        )
    return np.array(out)


def gains(p, x, h, delay=0):
    values = pd.Series(x, index=p.index).shift(delay)
    return table(
        [
            (p.index[j], p.index[j + h], v, int(p.adjClose.iat[j + h] > p.adjOpen.iat[j + 1]), np.nan)
            for j, v in enumerate(values.to_numpy()[:-h])
            if np.isfinite(v)
        ]
    )


def market(p):
    c = p.adjClose
    br = c.shift().rolling(63).max()
    out = {
        "BREAK": gains(p, (c > br).where(br.notna()).astype(float), 20),
        "STRUCT": gains(p, structure(p.adjHigh.to_numpy(), p.adjLow.to_numpy()), 20),
        "REV": gains(p, (c > c.shift(5)).where(c.shift(5).notna()).astype(float), 5),
    }
    r = pd.read_csv(DATA / "put.csv", skiprows=2)
    r.index = pd.to_datetime(r.iloc[:, 0].str.strip(), format="%m/%d/%Y")
    r = r.loc["2012-06-11":].iloc[:, -1].astype(float)
    assert r.index.is_unique
    for lag in (0, 1):
        out["PUT" if not lag else "PUT_delay"] = gains(p, r.reindex(p.index), 5, lag)
    return out


def breadth():
    with zipfile.ZipFile(DATA / "ff.zip") as z:
        raw = z.read(z.namelist()[0]).decode("latin1").replace("\r", "")
    out = {}
    for kind in ["Value", "Equal"]:
        csv = raw.split("Average " + kind + " Weighted Returns -- Daily")[1].strip().split("\n\n")[0]
        r = pd.read_csv(io.StringIO(csv), index_col=0)
        r.index = pd.to_datetime(r.index.astype(str), format="%Y%m%d")
        r = r.loc["1970":]
        assert r.shape[1] == 49 and r.index.is_unique
        r = r.mask(r <= -99)
        # Exclude all 50 + 21 day windows touching a missing industry observation.
        valid = r.notna().all(axis=1).rolling(71).sum().shift(-21).eq(71)
        price = (1 + r / 100).cumprod()
        x = (price > price.rolling(50).mean()).mean(axis=1)
        y = (price.shift(-21) > price.shift(-1)).mean(axis=1)
        out["BREADTH" if kind == "Value" else "BREADTH_equal"] = table(
            [
                (r.index[i], r.index[i + 21], x.iat[i], int(y.iat[i] > 0.5), np.nan)
                for i in range(49, len(r) - 21)
                if valid.iat[i]
            ]
        )
    return out


def bond(p):
    z = pd.read_csv(
        DATA / "fedcurve",
        skiprows=9,
        usecols=["Date", "SVENY09", "SVENY10"],
        index_col=0,
        parse_dates=True,
        na_values="NA",
    )
    m = z.join(p.adjClose, how="inner").dropna().sort_index()
    dt = m.index.to_series().diff().dt.days / 365.25
    assert dt.max() < 0.04
    remaining = m.SVENY10 * (1 - dt) + m.SVENY09 * dt
    total = (10 * m.SVENY10.shift() - (10 - dt) * remaining) / 100
    corr = np.log(m.adjClose).diff().rolling(63).corr(total)
    return table([(m.index[j], m.index[j + 63], corr.iat[j], corr.iat[j + 63], np.nan) for j in range(63, len(m) - 63)])


def vintages(name):
    out = {}
    for f in sorted(DATA.glob(name + "_*.csv")):
        for k, v in pd.read_csv(f, index_col=0, parse_dates=True).items():
            d = D(k.split("_")[1])
            assert d not in out
            v = v.dropna()
            if name != "NFCI":
                v.index = v.index.to_period("M")
            out[d] = v
    assert list(out) == sorted(out)
    return out


def first_at(vint, month):
    for date, series in vint.items():
        if month in series.index:
            return date, series
    return None, None


def growth(v, t, n=3, power=1):
    if t not in v or t - n not in v:
        return np.nan
    return 100 * ((v[t] / v[t - n]) ** power - 1)


def quarter_growth(v, q):
    months = pd.period_range((q - 1).asfreq("M", "start"), periods=6, freq="M")
    a = v.reindex(months).values
    return 100 * (a[3:].mean() / a[:3].mean() - 1)


def macro():
    ip = vintages("INDPRO")
    out = {}
    for name, code in [("AMTMNO", "ORDERS"), ("PCEPILFE", "INFL"), ("NFCI", "FCI")]:
        vs = vintages(name)
        rows = []
        last = None
        for d, v in vs.items():
            m = v.index[-1]
            if m == last:
                continue
            last = m
            if code == "INFL":
                end, target = first_at(vs, m + 3)
                if end is None:
                    continue
                x = growth(v, m, 3, 4)
                base = growth(v, m, 12)
                y = growth(target, m + 3, 3, 4)
            else:
                if code == "FCI":
                    q = d.to_period("Q")
                    d = q.end_time.normalize()
                    if d > D("2026-12-20"):
                        continue
                known = ip[max(k for k in ip if k <= d)]
                latest = known.index[-1]
                if code == "FCI":
                    prior = latest.asfreq("Q") - int(latest.month % 3 != 0)
                    end, target = first_at(ip, (q + 1).asfreq("M", "end"))
                    if end is None:
                        continue
                    x = v.iloc[-1]
                    base = quarter_growth(known, prior)
                    y = quarter_growth(target, q + 1)
                else:
                    t = d.to_period("M") + 3
                    end, target = first_at(ip, t)
                    if end is None:
                        continue
                    x = growth(v, m)
                    base = growth(known, latest)
                    y = growth(target, t)
            if np.isfinite([x, y, base]).all():
                rows.append((d, end, x, y, base))
        out[code] = table(rows)
    return out


def valuation():
    a = pd.read_csv(DATA / "cape.csv", index_col=0, parse_dates=True)
    assert a.index.equals(pd.date_range(a.index[0], a.index[-1], freq="MS"))
    real = a.SP500 / a["Consumer Price Index"]
    cape = real.shift(1) / (a.Earnings / a["Consumer Price Index"]).shift(6).rolling(120).mean()
    gross = (
        (a.SP500 + a.Dividend / 12) / a.SP500.shift() * a["Consumer Price Index"].shift() / a["Consumer Price Index"]
    )
    total = gross.cumprod(skipna=False) if pd.notna(gross.iloc[0]) else gross.iloc[1:].cumprod(skipna=False)
    y = 100 * ((total.shift(-120) / total) ** 0.1 - 1)
    return table(
        [
            (d, d + pd.DateOffset(months=126), v, y.at[d], np.nan)
            for d, v in cape.dropna().items()
            if d + pd.DateOffset(months=126) <= D("2026-12-20")
        ]
    )


def credit():
    hy = (
        pd.read_csv(DATA / "hydec", index_col=0, parse_dates=True)
        .iloc[:, 0]
        .dropna()
        .resample("ME")
        .last()
        .loc[:"2026-11"]
    )
    change = hy.diff() * 100
    assert change.iloc[1:].notna().all()
    t = table(
        [
            (d + 7 * day, hy.index[i + 1] + 7 * day, int(change.iat[i] > 0), int(change.iat[i + 1] > 0), np.nan)
            for i, d in enumerate(hy.index[:-1])
            if i
        ]
    )
    t["bp"] = change.values[2:]
    return t


def positioning(p):
    frames = []
    for year in range(2010, 2025):
        file = "cot.zip" if year == 2023 else f"cot{year}.zip"
        a = pd.read_csv(DATA / file, encoding="latin1", low_memory=False)
        assert a.columns[14:16].tolist() == ["Lev_Money_Positions_Long_All", "Lev_Money_Positions_Short_All"]
        a = a.loc[a.iloc[:, 3].astype(str).str.strip() == "13874A"]
        assert a.iloc[:, 0].str.contains("E-MINI S&P 500", regex=False).all()
        frames.append(
            pd.Series(((a.iloc[:, 14] - a.iloc[:, 15]) / a.iloc[:, 7]).values, index=pd.to_datetime(a.iloc[:, 2]))
        )
    data = pd.concat(frames).sort_index()
    assert data.index.is_unique
    out = {}
    for lag in [3, 10]:
        rows = []
        for d, x in data.items():
            if (
                d.weekday() != 1
                or str(d)[:7] == "2013-10"
                or "2018-12" <= str(d)[:7] <= "2019-03"
                or "2023-01" <= str(d)[:7] <= "2023-03"
            ):
                continue
            date = d + lag * day
            j = p.index.searchsorted(date, side="right")
            end = p.index[j] + 27 * day
            if end > p.index[-1]:
                continue
            rows.append((date, end, x, int(p.adjClose.loc[p.index[j] : end].min() <= 0.95 * p.adjOpen.iloc[j]), np.nan))
        out["COT" if lag == 3 else "COT_delay"] = table(rows)
    return out


def policy(p):
    from openpyxl import load_workbook

    wb = load_workbook(DATA / "mpt.xlsx", read_only=True, data_only=True)
    sheet = wb["DATA"]
    sheet.reset_dimensions()
    odds = {}
    for a, b, _, field, val in sheet.iter_rows(min_row=2, max_col=5, values_only=True):
        if field and field.strip() == "Prob: cut":
            odds.setdefault(D(a), {})[D(b)] = float(val) / 100
    wb.close()
    dates = set()
    for f in [DATA / "policyfed"] + [DATA / f"fomc{y}" for y in range(2011, 2021)]:
        dates.update(re.findall(r"monetary(20\d{6})a\.htm", f.read_text()))
    # Other announcements, emergency decisions, and statements about long-term goals
    dates -= {"20191011", "20200303", "20200315", "20200323", "20200331", "20200827", "20250822"}
    assert len(dates) == 16 * 8 - 1
    rate = pd.read_csv(DATA / "DFEDTARU.recent", index_col=0, parse_dates=True).iloc[:, 0]
    rows = []
    for d in sorted(map(D, dates)):
        if d + day > rate.index[-1]:
            continue
        t = p.index[p.index.get_loc(d) - 20]
        valid = [k for k in odds if t - 7 * day <= k < t and any(ref >= d for ref in odds[k])]
        prob = np.nan
        if valid:
            dist = odds[max(valid)]
            prob = dist[min(ref for ref in dist if ref >= d)]
            assert 0 <= prob <= 1
        rows.append((t, d + day, prob, int(rate.at[d + day] < rate.at[t]), np.nan))
    return table(rows)


def prepare():
    p = spy()
    return {
        **market(p),
        **macro(),
        **breadth(),
        "BOND": bond(p),
        "VALUE": valuation(),
        "HY": credit(),
        **positioning(p),
        "POLICY": policy(p),
    }
