import numpy as np
import pandas as pd
import pytest

from backend.research.relative_strength_study import baskets, daily_score, portfolio, windows


def test_future_does_not_change_rank_or_backdate_fills():
    idx = pd.bdate_range("2013-01-01", "2014-04-08")
    p = pd.DataFrame({"A": np.arange(len(idx)) + 10.0}, index=idx)
    score, y = windows(p, 2014)
    assert score.iloc[0, 0] == pytest.approx(p.loc["2013-12-31", "A"] / p.loc["2013-01-31", "A"] - 1)
    assert y.iloc[0, 0] == pytest.approx(p.loc["2014-03-03", "A"] / p.loc["2014-02-03", "A"] - 1)
    p.loc["2014-01-01":] *= 5
    assert score.iloc[0, 0] == windows(p, 2014)[0].iloc[0, 0]


def test_ties_and_sector_balance():
    x = pd.DataFrame([[3, 3, 1, 2, 0]], columns=list("ABCDE"))
    hi, lo, ref = baskets(x, 1, [list("ABC"), list("DE")])
    assert hi.iloc[0].tolist() == [0.5, 0, 0, 0.5, 0]
    assert lo.iloc[0].tolist() == [0, 0, 0.5, 0, 0.5]
    assert ref.iloc[0, :3].sum() == pytest.approx(0.5)


def test_cost_drift_and_cash():
    w = pd.DataFrame([[0.5, 0.5], [0.5, 0.5]])
    y = pd.DataFrame([[0.5, -0.5], [0.0, 0.0]])
    net, _ = portfolio(w, y, 10)
    np.testing.assert_allclose(net, [-0.001, -0.0015])
    np.testing.assert_allclose(portfolio(w * 0, y, 10)[0], 0)
    with pytest.raises(ValueError):
        portfolio(w * 2, y, 10)


def test_score_no_warmup_backfill():
    p = pd.DataFrame({"A": np.ones(256)})
    r = daily_score(p, p, p.A)
    assert r.iloc[:251].isna().all().all()
    assert (r.iloc[251:] == 0).all().all()
