import json

import numpy as np
import pandas as pd
import pytest

from backend.research import iv_data
from backend.research import iv_study as iv


def fake():
    dates = iv_data.sessions()
    rng = np.random.default_rng(455)
    return pd.DataFrame(
        {"SPX": 100 * np.exp(rng.normal(0, 0.01, len(dates)).cumsum()), "VIX": rng.uniform(10, 40, len(dates))},
        index=dates,
    )


def test_calendar_windows():
    f = fake()
    obs = iv.observations(f)
    t = pd.Timestamp("2021-12-03")
    x = obs.loc[t]
    assert x.maturity == pd.Timestamp("2022-01-02") and x.target_last == pd.Timestamp("2021-12-31")
    r = np.log(f.SPX / f.SPX.shift())
    for left, right, col in [(t - iv.H, t, "trailing"), (t, t + iv.H, "actual")]:
        selected = r[(r.index > left) & (r.index <= right)]
        assert x[col] == pytest.approx(100 * np.sqrt(365 / 30 * sum(selected**2)))
    assert obs.index[-1] + iv.H <= f.index[-1]
    assert (iv.separated(obs).index.to_series().diff().dropna() >= iv.H).all()


def test_exclusion_and_alignment():
    f = fake()
    t = pd.Timestamp("2019-02-28")
    cleaned = iv.observations(f, t)
    assert ((cleaned.target_last < t) | (cleaned.trailing_start > t)).all()
    assert t not in cleaned.index
    with pytest.raises(ValueError):
        iv_data.align(f.SPX.drop(t), f.index, 0)
    with pytest.raises(ValueError):
        iv_data.align(pd.concat([f.SPX, f.SPX]), f.index, 0)


def test_no_lookahead():
    f = fake()
    start, end = "2012-01-01", "2016-12-31"
    g = iv.fit_predict(iv.observations(f), start, end)
    t = g.index[71]
    f.loc[f.index > t, "VIX"] *= 2
    f.loc[f.index > t, "SPX"] *= 1.5
    new = iv.fit_predict(iv.observations(f), start, end)
    pd.testing.assert_frame_equal(g.loc[:t, list(iv.MODELS)], new.loc[:t, list(iv.MODELS)])
    assert new.loc[t, "actual"] != g.loc[t, "actual"]
    assert g.training_maturity.max() < pd.Timestamp(start)
    assert g.maturity.max() <= pd.Timestamp(end)


def test_synthetic_pipeline_and_decisions():
    p = iv.plan()
    scores, audit = iv.evaluate(fake(), p)
    json.dumps(scores, allow_nan=False)
    assert len(audit) == 4928 and scores["disjoint"]["n"] == 235
    assert sum(g["n"] for g in scores["bands"].values()) == len(audit)
    assert scores["bootstrap"]["valid"] == 5000
    for g in [*scores["blocks"].values(), scores["pooled"]]:
        g["calibrated"]["skill"] = 0.02
    scores["bootstrap"]["ci95"] = [0.001, 0.05]
    assert iv.decide(scores, p) == "PROMISING"
    scores["bootstrap"]["ci95"] = [-0.01, 0.05]
    assert iv.decide(scores, p) == "INCONCLUSIVE"
    scores["bootstrap"]["ci95"] = [-0.01, 0.009]
    assert iv.decide(scores, p) == "REJECTED_FOR_MINIMUM"
    scores["bands"]["30plus"]["n"] = 90
    assert iv.decide(scores, p) == "INCONCLUSIVE"


def test_calibration_and_zero_error():
    obs = iv.observations(fake())
    obs["actual"] = 0.75 * obs.raw
    g = iv.fit_predict(obs, "2007-01-01", "2011-12-31")
    assert g.calibrated_factor.iloc[0] == pytest.approx(0.75)
    assert iv.summarize(g)["calibrated"]["skill"] == pytest.approx(1)
    g["trailing_loss"] = 0
    assert iv.bootstrap([g], iv.plan())["valid"] == 0
