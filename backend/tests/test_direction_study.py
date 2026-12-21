"""Acceptance checks use artificial prices only. No other markets or studies."""

import numpy as np
import pandas as pd
import pytest

from backend.research.direction_study import (
    METRICS,
    check_prices,
    classification,
    decide,
    errors,
    fit,
    forecasts,
    intervals,
    metric,
    outcomes,
    plan,
    states,
)


def synthetic():
    dates = pd.bdate_range("2006-01-03", "2026-12-11")
    close = 100 + np.cos(np.arange(len(dates)) * 0.05)
    return pd.DataFrame({"adjOpen": close - 0.1, "adjClose": close}, index=dates)


def test_worked_example_and_fallback():
    f = pd.DataFrame(
        {
            "state": ["A"] * 700 + ["B"] * 300,
            "direction": [1] * 455 + [0] * 245 + [1] * 145 + [0] * 155,
            "signed": np.arange(1000) - 500,
            "absolute": abs(np.arange(1000) - 500),
        }
    )
    count, ok, base, models = fit(f, 50)
    assert ok and count == {"A": 700, "B": 300}
    assert base["direction"] == 0.60 and models["A"]["direction"] == 0.65
    assert base["signed"] == -0.5 and base["absolute"] == 250
    for prob, expected in [(0.65, [0.1225, 0.4225]), (0.60, [0.16, 0.36])]:
        assert [errors(y, prob, "direction") for y in (1, 0)] == pytest.approx(expected)
    _, ok, base, models = fit(f[:749], 50)
    assert not ok and models["A"] == models["B"] == base
    assert fit(f[:750], 50)[1]
    y = np.array([1, 0, 1, 0])
    assert classification(y, np.array([0.5, 0.4, 0.8, 0.6])) == {
        "tp": 1,
        "tn": 1,
        "fp": 1,
        "fn": 1,
        "accuracy": 0.5,
        "balanced_accuracy": 0.5,
    }


def test_tie_holiday_and_bad_inputs():
    idx = pd.to_datetime(["2024-07-03", "2024-07-05", "2024-07-08"])
    prices = pd.DataFrame({"adjOpen": [80, 100, 130], "adjClose": [90, 100, 150]}, index=idx, dtype=float)
    check_prices(prices, idx)
    assert outcomes(prices, 1).direction.tolist()[:2] == [0, 1]
    assert outcomes(prices, 2).signed.iloc[0] == 50
    assert outcomes(prices, 2).direction.iloc[1:].isna().all()
    for bad in (
        prices.iloc[1:],
        prices.iloc[::-1],
        prices.iloc[[0, 0, 2]],
        prices * 0,
        prices * np.inf,
        prices * np.nan,
    ):
        with pytest.raises(ValueError):
            check_prices(bad, idx)
    s = states(pd.Series([3.0] * 200 + [2.0]), 200)
    assert s.iloc[:199].isna().all() and s.iloc[199:].tolist() == ["A", "B"]


def test_all_boundaries_and_causal_predictions():
    bars = synthetic()
    p = plan()
    for h in p["horizons"]:
        original = forecasts(bars, p, h)
        for (start, end), frame in zip(p["blocks"], original, strict=True):
            dates = bars.loc[str(start) : str(end)].index
            assert frame.index.equals(dates[:-h])
            assert (frame.endpoint == dates[h:]).all() and (frame.entry == dates[1 : 1 + len(frame)]).all()
            pos = bars.index.get_loc(dates[0])
            assert (frame.training_end == bars.index[pos - 1]).all()
            assert (frame.training_last_origin == bars.index[pos - h - 1]).all()
            assert (frame.training_A + frame.training_B == pos - h - 199).all()
        cutoff = original[1].index[134]
        changed = bars.copy()
        changed.loc[changed.index > cutoff] *= 1.2
        changed.loc[changed.index > cutoff, "adjClose"] *= 0.7
        updated = forecasts(changed, p, h)
        for before, after in zip(original[:2], updated[:2], strict=True):
            cols = ["state", "training_A", "training_B"] + [
                k + "_" + s for k in METRICS for s in ["forecast", "baseline"]
            ]
            pd.testing.assert_frame_equal(before.loc[:cutoff, cols], after.loc[:cutoff, cols])
        next_open = bars.copy()
        next_open.loc[original[1].loc[cutoff, "entry"], "adjOpen"] *= 2
        new = forecasts(next_open, p, h)[1]
        assert new.loc[cutoff, "signed"] != original[1].loc[cutoff, "signed"]
        pd.testing.assert_frame_equal(original[1][cols], new[cols])


def test_resampling_uses_paired_errors_and_handles_invalid_denominators():
    f = pd.DataFrame({k + "_" + m + "_error": np.arange(136.0) for k in METRICS for m in ("forecast", "baseline")})
    assert metric(f, "direction")["skill"] == 0
    p = plan()
    ci = intervals([f], 20, p)
    assert ci["direction"]["ci95"] == [0.0, 0.0]
    f["direction_forecast_error"] *= 0.75
    f["signed_baseline_error"] = 0
    ci = intervals([f], 20, p)
    assert ci["direction"]["ci95"] == pytest.approx([0.25, 0.25])
    assert ci["signed"]["invalid"] == 5000


def test_verdict_boundary_and_precedence():
    p = plan()
    score = {
        "blocks": {i: {"supported": True, "direction": {"skill": 0.02 if i else -0.01}} for i in range(4)},
        "pooled": {"n": 3428, "by_state": {"A": {"n": 3228}, "B": {"n": 200}}, "direction": {"skill": 0.01}},
        "disjoint": {"n": 40},
        "bootstrap": {"direction": {"ci95": [0.001, 0.02], "invalid": 50}},
    }
    assert decide(score, p) == "PROMISING"
    score["blocks"][1]["direction"]["skill"] = 0
    assert decide(score, p) == "INCONCLUSIVE"
    score["bootstrap"]["direction"]["ci95"] = [-0.04, 0.009]
    score["pooled"]["direction"]["skill"] = -0.01
    assert decide(score, p) == "REJECTED_FOR_MINIMUM"
    score["bootstrap"]["direction"]["invalid"] = 51
    assert decide(score, p) == "INCONCLUSIVE"
    score["bootstrap"]["direction"]["invalid"] = 0
    score["blocks"][1]["supported"] = False
    assert decide(score, p) == "INCONCLUSIVE"
