"""Read-only audit of fixed v1.2 research fills. Load only locally generated tapes."""

import json
import pickle

import numpy as np
import pandas as pd

from backend.fetch_tiingo import _normalize_tiingo_rows
from backend.resample import resample_ohlcv
from backend.research import challenger_lab as lab
from backend.research import registry


def trade_metrics(frame):
    if frame.empty:
        return {"n": 0}
    ret = frame.return_pct - 0.10
    risk = frame.entry_price - frame.inv_price
    if (risk <= 0).any():
        raise ValueError("Rounded risk is not positive")
    r = frame.r_multiple - 0.001 * frame.entry_price / risk
    losses = -ret[ret < 0].sum()
    return {
        "n": len(frame),
        "net_r": r.mean(),
        "net_return_pct": ret.mean(),
        "net_pf": ret[ret > 0].sum() / losses if losses else None,
        "win_pct": 100 * (ret > 0).mean(),
        "total_r": r.sum(),
        "entry_months": frame.entry_date.str[:7].nunique(),
    }


def diagnostic(dev, tapes_dir, features):
    from backend.research.market_regime import prices

    splits = registry.load_universe_splits()
    if set(dev) != set(splits["dev"]) or set(dev) & set(splits["holdout"]):
        raise ValueError("Only the frozen development split is permitted")
    tapes = {}
    indicators = {}
    for sym, (path, sha) in dev.items():
        prices(path, sha)
        daily = _normalize_tiingo_rows(json.loads(path.read_bytes()))
        tape = pickle.loads((tapes_dir / f"{sym}.pkl").read_bytes())
        indicators[sym] = {}
        for tf, df in [("daily", daily), ("weekly", resample_ohlcv(daily, "weekly"))]:
            sc = lab.compute_tf_sidecar(df)
            if sc["dates"] != tape[tf]["dates"]:
                raise ValueError(f"Tape dates differ for {sym} {tf}")
            for field in ("open", "high", "low", "close"):
                np.testing.assert_allclose(tape[tf][field + "s"], df[field], rtol=1e-6)
            indicators[sym][tf] = sc
        tapes[sym] = tape
    inputs = {"tickers": indicators, "spy_regime": lab._compute_spy_regime()}
    output = {}
    for tf, champ in registry.load_champions().items():
        trades = []
        baseline = lab._evaluate_spec_on_tapes(tapes, inputs, tf, champ["spec"], trade_log=trades)["all"]
        fields = ("n", "win_rate", "avg_r", "pf", "cohort_sharpe")
        match = all(baseline[k] == champ["dev"][k] for k in fields)
        output[tf] = {"matched": match, "baseline": baseline}
        if not match:
            continue
        df = pd.DataFrame(trades)
        df = df.loc[(df.signal_date >= "2013-01-01") & (df.exit_date <= str(features.index[-1].date()))]
        state = features.elevated.reindex(
            pd.to_datetime(df.signal_date), method="ffill", tolerance=pd.Timedelta(days=3)
        )
        if state.isna().any():
            raise ValueError("Missing risk at signal date")
        high = state.to_numpy() == 1
        output[tf].update(all=trade_metrics(df), ordinary=trade_metrics(df[~high]), elevated=trade_metrics(df[high]))
    return output
