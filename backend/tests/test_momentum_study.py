import json

import numpy as np
import pandas as pd
import pytest

from backend.research import momentum_study as m


def synthetic():
    calendar = m.xc.get_calendar("XNYS", start="2006-01-01", end="2026-12-31").sessions
    index = calendar[calendar <= "2026-12-11"]
    close = 100 + np.random.default_rng(800).normal(size=len(index))
    return pd.DataFrame({"adjOpen": 100.0, "adjClose": close}, index=index), calendar


def test_cutoffs_holidays_ties_and_open():
    bars, calendar = synthetic()
    bars[:] = 100.0
    x = m.complete_months(bars, calendar)
    assert str(x.index[-1]) == "2026-11"
    assert str(x.loc["2021-05", "endpoint"].date()) == "2021-05-28"
    f = m.paired(x)
    assert f.iloc[0].state == "nonpositive" and not f.up.any()
    assert f.iloc[0].reference == x.iloc[0].endpoint
    assert f.iloc[0].origin == x.iloc[12].endpoint
    assert f.iloc[0].entry == x.iloc[13].entry
    x.loc["2007-01", "close"] = 101
    x.loc["2007-02", "opening"] = 95
    assert m.paired(x).iloc[0].state == "positive" and m.paired(x).iloc[0].up == 1
    with pytest.raises(ValueError):
        m.complete_months(bars.drop(index=bars.index[10]), calendar)


def test_manual_forecasts_and_sparse_support():
    f = pd.DataFrame({"up": [1, 1, 1, 0, 0, 1], "state": ["positive", "nonpositive"] * 3})
    p = {"training_pairs": 4, "min_training_per_state": 2}
    g = m.forecasts(f, p)
    assert g.forecast.tolist() == [1, 0.5]
    assert g.baseline.tolist() == [0.75, 0.6]
    assert g.forecast_error.tolist() == [1, 0.25]
    p["min_training_per_state"] = 3
    sparse = m.forecasts(f, p)
    assert not sparse.supported.any() and sparse.forecast.equals(sparse.baseline)


def test_causality_and_coverage():
    bars, _ = synthetic()
    p = m.inputs()
    scores, first = m.evaluate(bars, p)
    json.dumps(scores, allow_nan=False)
    assert len(first) == 167 and first.iloc[0].training_n == 71
    assert list(first.index.year).count(2026) == 11
    t = first.iloc[48].origin
    bars.loc[bars.index > t, "adjClose"] = 10.0
    bars.loc[bars.index > t, "adjOpen"] = 200.0
    _, after = m.evaluate(bars, p)
    columns = ["state", "training_n", "training_positive", "baseline", "forecast"]
    pd.testing.assert_frame_equal(first.iloc[:49][columns], after.iloc[:49][columns])
    assert after.iloc[48].up == 0


def test_decisions_and_bootstrap():
    p = m.inputs()
    scores = {
        "pooled": {
            "unsupported": 0,
            "up": 90,
            "non_up": 77,
            "by_state": {s: {"n": 50} for s in m.STATES},
            "skill": 0.02,
            "spread": 0.05,
        },
        "blocks": {j: {"skill": 0.02} for j in range(4)},
        "runs": {s: 5 for s in m.STATES},
        "bootstrap": {"valid": 5000, "ci95": [0.01, 0.05]},
    }
    assert m.decide(scores, p) == "PROMISING"
    scores["pooled"]["spread"] = -0.05
    assert m.decide(scores, p) == "INCONCLUSIVE"
    scores["bootstrap"]["ci95"] = [-0.03, 0.009]
    assert m.decide(scores, p) == "REJECTED_FOR_MINIMUM"
    scores["runs"]["positive"] = 2
    assert m.decide(scores, p) == "INCONCLUSIVE"
    g = pd.DataFrame({"forecast_error": [0.2] * 14, "baseline_error": [0.2] * 14})
    assert m.bootstrap([g], p)["ci95"] == [0, 0]
    g["baseline_error"] = 0.0
    assert m.bootstrap([g], p)["valid"] == 0
