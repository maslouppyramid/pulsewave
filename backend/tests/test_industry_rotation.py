import numpy as np
import pandas as pd
import pytest

from backend.research.industry_rotation import allocate, decide, interval, portfolio, schedule, transitions


def test_formation_skips_last_month_and_fills_later():
    dates = pd.bdate_range("2015-01-01", "2016-05-17")
    p = pd.DataFrame({"A": np.arange(len(dates)) + 1.0}, index=dates)
    x, _, y, entries = schedule(p, p, p)
    assert x.index[0] == pd.Timestamp("2016-01-29")
    assert x.iloc[0, 0] == pytest.approx(p.at["2015-12-31", "A"] / p.at["2015-01-30", "A"] - 1)
    assert entries[0] == pd.Timestamp("2016-02-01")
    assert y.iloc[0, 0] == pytest.approx(p.at["2016-03-01", "A"] / p.at["2016-02-01", "A"] - 1)
    assert y.iloc[-1].isna().all()
    p.loc["2016-01-01":] *= 2
    assert schedule(p, p, p)[0].iloc[0, 0] == x.iloc[0, 0]
    p.loc["2016-02-01"] = 0
    with pytest.raises(ValueError):
        schedule(p, p, p)


def test_fixed_weights_and_lagged_comparison():
    x = pd.DataFrame([[1] * 9, [1] * 8 + [2]], columns=list("ABCDEFGHI"))
    w, b, r = allocate(x, x.notna())
    assert list(w.columns[w.iloc[0] > 0]) == list("ABCD")
    assert list(w.columns[w.iloc[1] > 0]) == list("ABCI")
    assert np.allclose(b, 1 / 9)
    y = x * 0.0
    y.iloc[1, -1] = 0.1
    t = transitions(w, r, y)
    assert t["retained"] == 0.75 and t["changed"] == 1 and t["entry_gap_bp"] == pytest.approx(1000)
    w, b, _ = allocate(x, x.columns.to_series().ne("I").to_frame().T.set_axis([0]).reindex([0, 1]).ffill())
    assert (w.I == 0).all() and (b.I == 0).all()
    with pytest.raises(ValueError):
        allocate(x, x < 1)


def test_full_switch_and_liquidation():
    w = pd.DataFrame([[1.0, 0.0], [0.0, 1.0]])
    r, _ = portfolio(w, w * 0, 10)
    np.testing.assert_allclose(1 + r, [1 / 1.001, (0.999 / 1.001) * 0.999])
    with pytest.raises(ValueError):
        portfolio(w, w.iloc[::-1], 0)


def test_drift_and_cashless_drawdown():
    w = pd.DataFrame([[0.5, 0.5], [0.5, 0.5]])
    y = pd.DataFrame([[0.3, -0.3], [0.0, 0.0]])
    r, _ = portfolio(w, y, 10)
    assert r.iloc[1] == pytest.approx((1 - 0.001 * 0.3) * 0.999 - 1)
    assert interval(np.ones(121)) == [1.0, 1.0]


def test_rejection_requires_coverage_and_pass_requires_risk_control():
    p = {"gap_bp": 11, "leaders": {"drawdown": -0.35}, "benchmark": {"drawdown": -0.25}}
    bands = [{"n": 30, "gap_bp": 8}] * 4
    assert decide(p, [2, 30], bands, p) == "INCONCLUSIVE"
    assert decide(p, [-10, 9], bands, p) == "REJECTED_FOR_MINIMUM"
    assert decide(p, [-10, 9], bands[:3], p) == "INCONCLUSIVE"
    p["leaders"]["drawdown"] = -0.25
    assert decide(p, [2, 30], bands, p) == "PROMISING"


def test_stale_formation_drops_only_one_fund_on_one_date():
    idx = pd.bdate_range("2015-01-01", "2016-08-31")
    p = pd.DataFrame(1.0, index=idx, columns=list("ABCDEFGHI"))
    vol = p.copy()
    vol.loc["2015-01-30", "A"] = 0
    scores = schedule(p, vol, p)[0]
    assert scores.isna().sum().sum() == 1
    w, b, _ = allocate(scores, scores.notna())
    assert w.A.iloc[0] == b.A.iloc[0] == 0
    assert b.B.iloc[0] == 1 / 8 and b.B.iloc[1] == 1 / 9
