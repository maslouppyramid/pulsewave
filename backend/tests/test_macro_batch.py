"""Synthetic checks. No historical results consumed by the tests."""

import numpy as np
import pandas as pd
import pytest

from backend.research import macro_batch as b
from backend.research import macro_batch_data as m


def test_structure_never_backdates_and_rejects_ties():
    a = np.array([1, 2, 5, 2, 1, 3, 4, 6, 4, 2, 3, 4, 3, 1, 2], float)
    x = m.structure(a, a)
    assert np.isnan(x[:11]).all() and x[11] == 1
    for i in range(len(a)):
        np.testing.assert_equal(x[i], m.structure(a[: i + 1], a[: i + 1])[-1])
    a[8] = 6
    assert np.isnan(m.structure(a, a)[11])


def test_next_open_and_exact_endpoint():
    p = pd.DataFrame(
        {"adjOpen": [1, 10, 50, 12], "adjClose": [1, 10, 9, 50]}, index=pd.date_range("2011-01-01", periods=4)
    )
    assert m.gains(p, [0, 1, 0, 0], 2).y.tolist() == [0, 0]
    assert m.gains(p, [0, 1, 0, 0], 1, 1).x.tolist() == [0, 1]


def test_first_release_and_growth():
    months = pd.period_range("2020-01", periods=6, freq="M")
    v = pd.Series([10] * 3 + [11] * 3, index=months)
    assert m.quarter_growth(v, pd.Period("2020Q2")) == pytest.approx(10)
    assert m.growth(v, months[-1], 3, 4) == pytest.approx(46.41)
    assert m.first_at({1: v[:3], 2: v, 3: v + 1}, months[-1])[0] == 2
    assert np.isnan(m.growth(v, months[1]))


@pytest.mark.parametrize("k", list(b.SETTINGS))
def test_frozen_fits(k):
    year = int(str(b.SETTINGS[k][0][0])[:4])
    dates = pd.date_range(str(year - 6), periods=150, freq="MS")
    t = m.table([(d, d + pd.Timedelta(days=93), i % 2, i % 3 == 1, np.nan) for i, d in enumerate(dates)])
    t["bp"] = 1.0
    t["y"] = t.y.astype(float)
    o = b.forecast(k, t)
    assert (o.fit_end < o.index).all()
    t.loc[t.end >= o.index[0], "y"] = 1.0
    assert b.forecast(k, t).pred.iloc[0] == o.pred.iloc[0]
    if k not in ["HY", "POLICY"]:
        assert o.fit_end.iloc[0] < pd.Timestamp(str(year))
    q = b.disjoint(o)
    assert (q.index[1:] > q.end.iloc[:-1].to_numpy()).all()


def test_paired_blocks_and_zero_denominator():
    t = pd.DataFrame({"period": [0, 0, 1, 1], "pred_loss": [1, 2, 1, 2], "base_loss": [2, 4, 2, 4]})
    assert b.bootstrap(t, 1, 1) == ([0.5, 0.5], [0.5, 0.5], 5000)
    t["base_loss"] = 0.0
    assert b.bootstrap(t, 2, 1) == (None, None, 0)


def test_policy_direction_uses_probability_of_cut():
    assert b.SETTINGS["POLICY"][2] == 1
