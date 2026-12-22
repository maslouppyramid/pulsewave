import numpy as np
import pandas as pd
import pytest

from backend.research import package_review as study
from backend.research import price_studies as event


def test_prior_level_and_first_crossing():
    x = pd.DataFrame({"A": [100.0, 94.0, 97.0, 98.0, 100.0, 101.0, 105.0]})
    high, flags = event.levels(x, 5)
    assert high.iloc[5, 0] == 100
    assert flags["break"].iloc[5, 0]
    high, flags = event.levels(x, 3)
    assert flags["near"].iloc[3, 0]
    assert not flags["break"].iloc[3, 0]


def test_price_wait_idle_and_delayed():
    x = np.full((50, 2), 100.0)
    opens = x.copy()
    opens[3, 1] = 200
    spy = np.arange(100.0, 150.0)
    direct, wait = event.timing(x, opens, spy, spy, np.array([0, 0]), np.array([0, 1]), np.array([0, 2]))
    assert wait[0] == pytest.approx(0)
    assert direct[0] == pytest.approx(999 / 1001 - 142 / 101)
    assert wait[1] == pytest.approx(103 / 101 * 0.5 * 999 / 1001 - 142 / 101)


def test_rolling_volume_excludes_today_and_no_future():
    p = pd.DataFrame({"A": np.arange(1.0, 91.0)})
    vol = p * 0 + 10
    vol.iloc[79] = 15
    f = event.flags(p, vol, p.A * 0 + 1, None)
    assert f["volume"].iloc[79, 0] and f["market"].iloc[79, 0]
    p.iloc[80:] *= 100
    pd.testing.assert_frame_equal(f["market"].iloc[:80], event.flags(p, vol, p.A * 0 + 1, None)["market"].iloc[:80])


def test_frozen_residual_model():
    y, m, g = np.random.default_rng(6).normal(size=(3, 252))
    result = study.innovation(y, m, g)
    assert study.innovation(y + 3 * m + 4 * g + 1, m, g) == pytest.approx(result)
    y[-63:] += 1
    assert study.innovation(y, m, g) > result


def test_bank_empty_months_and_paired_ci():
    t = pd.Series([1.0, 2.0, 3.0], index=[0, 3, 4])
    b = event.bounds(t, range(6), 4, t - 1)
    assert b["adjusted"] == pytest.approx([1, 1])


def test_strata_do_not_mix():
    t = pd.DataFrame(
        {"industry": [True, False, False], "distance": [0.01, 0.011, 0.004], "risk": [0.02] * 3, "delay": [2, 0, 1]}
    )
    assert event.near_compare(t)["lift"] == 1


def test_false_break_can_recover():
    dates = pd.bdate_range("2015", periods=350)
    p = pd.DataFrame({"A": 100.0, "SPY": 100.0}, index=dates)
    p.iloc[270, 0] = 101
    p.iloc[273:, 0] = 102
    t, _ = event.ledger(p, p, p[["A"]], None)
    row = t[(t.k == 63) & (t.h == 21) & (t.kind == "break")].iloc[0]
    assert row.false5 and row.held and row.continuation
    assert row.net == pytest.approx(1.02 * 999 / 1001 - 1)


def test_cash_and_full_investment():
    y = pd.DataFrame({"A": [0.1, 0.3, -0.2], "B": [0.2, -0.1, 0.2]})
    w = y * 0 + 0.5
    np.testing.assert_allclose(study.capped(w, y, 10)[0], study.rotation.portfolio(w, y, 10)[0])
    np.testing.assert_allclose(study.capped(w * 0, y, 10)[0], 0)


def test_display_strength_requires_complete_bars():
    from backend.research.breakout_watch import strength

    p = np.arange(100.0, 164.0)
    expected = (p[-1] / p[-2] - 1) / (p[1:] / p[:-1] - 1).std(ddof=1)
    assert strength(p) == pytest.approx(expected)
    assert strength(p[:-1]) is None
    assert strength(np.ones(64)) is None
    p[3] = np.nan
    assert strength(p) is None
