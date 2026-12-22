import numpy as np
import pandas as pd
import pytest

from backend.research import fresh_returns as fr


def test_overlap_and_terminal_liquidation():
    prices = np.array([[1, 1], [2, 1], [2, 2], [2, 2]], dtype=float)
    basket = np.full((4, 2), 0.5)
    w = basket.copy()
    w[0] = [1, 0]
    m, y = fr.simulate(prices, np.arange(4), w, basket, 2, 0)
    assert m["active_months"] == 2
    # First account doubles. Other account begins passive and rebalances on day two.
    assert y[0] == pytest.approx(0.75)
    assert m["end"] == pytest.approx(2.125)
    flat = np.ones_like(prices)
    m, _ = fr.simulate(flat, np.arange(4), basket, basket, 2, 10)
    assert m["end"] == pytest.approx(0.999 / 1.001)
    assert m["daily_dd"] == pytest.approx(m["end"] - 1)


def test_resize_self_financing():
    a = np.array([0.6, 0.4])
    b, t = fr.resize(a, np.array([0.6, 0.4]), 0.001)
    assert t == pytest.approx(0)
    b, t = fr.resize(a, np.array([0, 1]), 0.001)
    assert b.sum() + 0.001 * t == pytest.approx(1)
    assert t == pytest.approx(0.6 + b[1] - 0.4)


def test_drawdown_between_fills():
    x = np.array([[1.0], [2.0], [0.8], [1.1]])
    w = np.ones((2, 1))
    m, y = fr.simulate(x, [0, 3], w, w, 1, 0)
    assert y[0] == pytest.approx(0.1)
    assert m["daily_dd"] == pytest.approx(-0.6)


def test_event_clock_and_excursion():
    p = pd.DataFrame({"A": [5.0, 1.0, 0.5, 1.2], "B": [1.0, 1.0, 1.0, 1.0]})
    r = pd.DataFrame({"A": [1, 2], "B": [2, 1]}, index=pd.date_range("2000", periods=2, freq="ME"))
    flags = {"Fresh": np.array([[True, False], [True, False]])}
    e = fr.events(p, r, [1, 3], flags, np.full((2, 2), 0.5), 1)
    assert len(e) == 1
    assert e.net.iloc[0] == pytest.approx(1.2 * 0.999 / 1.001 - 1)
    assert e.excursion.iloc[0] == pytest.approx(0.5 / 1.001 - 1)
    assert e.basket.iloc[0] == pytest.approx(0.1)


def test_block_draws_keep_empty_months():
    assert fr.bounds(np.ones(20)) == [1, 1]
    a = np.tile([1.0, 0, 0], 10)
    assert fr.bounds(a * 2, a) == [2, 2]


def test_no_lookahead_in_signals():
    rng = np.random.default_rng(100)
    p = pd.DataFrame((1 + rng.normal(0, 0.01, (850, 10))).cumprod(axis=0), index=pd.bdate_range("2010", periods=850))
    _r, fill, flags, w = fr.formation(p, None)
    assert flags["Fresh"].any()
    p.iloc[fill[10] :, 3] *= 5
    changed = fr.formation(p, None)[3]
    for k in w:
        np.testing.assert_equal(w[k][:11], changed[k][:11])


def test_equal_exposure_roundoff():
    assert fr.monthly_counts(np.array([1e-11, -1e-11, 1, -1])) == {"ahead": 0.25, "tied": 0.5}
