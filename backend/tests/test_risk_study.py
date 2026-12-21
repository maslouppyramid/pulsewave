import json

import numpy as np
import pandas as pd
import pytest

from backend.research import risk_study as r


def prices():
    dates = pd.bdate_range("2008-01-01", "2014-12-31")
    close = np.exp(np.random.default_rng(401).normal(0, 0.02, len(dates)).cumsum()) * 100
    return pd.DataFrame({"adjOpen": close, "adjClose": close}, index=dates)


def test_clock():
    bars = prices().iloc[:22].copy()
    bars[:] = 100
    bars.iloc[0, 1] = 70
    bars.iloc[21, 1] = 95
    assert r.hits(bars).tolist() == [0, 20]
    bars.iloc[1, 1] = 95
    assert r.hits(bars).tolist() == [1, 20]
    s = r.signals(pd.Series([100.0] * 300))
    assert s.cutoff.first_valid_index() == 272 and not s.elevated.any()
    bars = prices()
    vol = r.signals(bars.adjClose)
    assert vol.cutoff.iloc[330] == pytest.approx(np.quantile(vol.volatility.iloc[78:330], 0.75))


def test_future_cannot_change_forecast():
    p, _ = r.inputs()
    p["blocks"] = [[2013, 2013], [2014, 2014]]
    bars = prices()
    periods = list(r.forecasts(bars, p))
    for f in periods:
        assert f.training_end.max() < f.index.min()
        assert f.endpoint.max().year == f.index.min().year
        assert f.last_training_origin.iloc[0] == bars.index[bars.index.get_loc(f.index.min()) - 21]
    end = periods[0].index[50]
    bars.loc[bars.index > end, "adjOpen"] *= 10
    bars.loc[bars.index > end, "adjClose"] *= 0.2
    before = periods[0].loc[:end]
    after = next(r.forecasts(bars, p)).loc[:end]
    cols = ["volatility", "cutoff", "elevated", "baseline", "forecast"]
    pd.testing.assert_frame_equal(before[cols], after[cols])
    assert after.event.iloc[-1] == 1
    p["min_training_per_state"] = 100000
    f = next(r.forecasts(bars, p))
    assert not f.supported.any() and f.baseline.equals(f.forecast)


def test_episode_boundaries_and_late_alerts():
    hit = np.zeros(80, int)
    hit[[0, 3, 22, 42, 45, 65]] = [7, 4, 1, 3, 5, 2]
    flag = np.zeros(80, bool)
    flag[[0, 3, 44, 45]] = True
    a, b, c = list(r.episodes(hit, flag))
    assert (a["first"], a["end"], a["lead"]) == (7, 42, 7)
    assert b["lead"] is None and b["recent"] and b["any_member"]
    assert not c["recent"] and not c["any_member"]
    assert r.episode_summary([a, b, c])["warned"] == 1
    assert r.episode_summary([])["median_lead"] is None


def test_decision_and_zero_denominators():
    p, _ = r.inputs()
    b = {"supported": True, "skill": 0.02, "episodes": {"total": 4}}
    scores = {
        "blocks": {str(i): b.copy() for i in range(4)},
        "pooled": {"calibration": {"a": {"n": 400}, "b": {"n": 400}}, "episodes": {"total": 16}, "skill": 0.01},
        "bootstrap": {"valid": 5000, "ci95": [0.001, 0.03]},
        "disjoint": {"n": 55},
    }
    assert r.decide(scores, p) == "PROMISING"
    scores["bootstrap"]["ci95"] = [-0.01, 0.02]
    assert r.decide(scores, p) == "INCONCLUSIVE"
    scores["bootstrap"]["ci95"] = [-0.03, 0.009]
    assert r.decide(scores, p) == "REJECTED_FOR_MINIMUM"
    scores["pooled"]["episodes"]["total"] = 11
    assert r.decide(scores, p) == "INCONCLUSIVE"
    f = pd.DataFrame({"forecast_error": [0.0] * 100, "baseline_error": [0.0] * 100})
    assert r.interval([f], p) == {"valid": 0, "ci95": [None, None]}


def test_synthetic_run_and_parent_guard():
    bars = prices()
    p, _ = r.inputs()
    p.update(blocks=[[2013, 2014]], resamples=100)
    f = next(r.forecasts(bars, p))
    p.update(expected_origins=len(f), expected_disjoint=len(f.iloc[::20]))
    prior = {
        "2013": {
            k: {"n": len(g), "event_pct": 100 * g.event.mean()}
            for k, g in [("on", f[f.elevated]), ("off", f[~f.elevated])]
        }
    }
    scores, _ = r.evaluate(bars, p, prior)
    json.dumps(scores, allow_nan=False)
    assert scores["pooled"]["episodes"]["total"] == len(scores["leave_episode_out"])
    prior["2013"]["on"]["n"] += 1
    with pytest.raises(ValueError, match="Parent"):
        r.evaluate(bars, p, prior)
