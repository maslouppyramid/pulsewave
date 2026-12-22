import numpy as np
import pandas as pd
import pytest

from backend.research import leadership_transitions as rs


def test_clock_and_future_independence():
    dates = pd.bdate_range("2015-01-01", "2016-09-15")
    p = pd.DataFrame({"A": np.arange(len(dates)) + 5.0, "B": 2.0}, index=dates)
    r, y = rs.monthly(p)
    assert r.index[0] == pd.Timestamp("2015-12-31")
    assert r.iloc[0].tolist() == [1, 2]
    expected = p.at["2016-04-01", "A"] / p.at["2016-01-01", "A"] - 1
    assert y[3].iloc[0].A == pytest.approx(expected)
    p.loc["2016-01-01":, "B"] *= 10000
    pd.testing.assert_series_equal(rs.monthly(p)[0].iloc[0], r.iloc[0])
    assert y[3].iloc[-3:].isna().all().all()


def test_risers_and_faders():
    r = pd.DataFrame({"A": [12, 11, 8], "B": [7, 8, 6], "C": [1, 1, 3], "D": [11, 9, 7], "E": [np.nan, 12, 9]})
    for rule, truth in [("EARLY", "A"), ("ACCEL", "A"), ("FADE", "C")]:
        ok, s = rs.classify(r, rule)
        assert list(r.columns[s.iloc[-1]]) == [truth]
        assert not s.iloc[:2].any().any()
        assert not ok.iloc[-1].E
    assert rs.classify(r, "ACCEL")[0].iloc[-1].B


def test_labels_require_complete_followup_and_no_backdating():
    r = pd.DataFrame(
        {"a": [12, 11, 8, 7, 4, 6], "b": [10, 10, 6, 3, np.nan, 1]},
        index=pd.date_range("2000-01-31", periods=6, freq="ME"),
    )
    t = rs.panel(r, "EARLY")
    assert len(t) == 2 and t.alert.all()
    assert t.lead.to_list() == [2, 0] and t.complete.to_list() == [True, False]
    assert not t.at_three.any()
    r.iloc[3:] = 15
    assert rs.panel(r, "EARLY").alert.all() and not rs.panel(r, "EARLY").hit.any()


def test_exact_rank_control_weights():
    data = np.array([[[2, 1, 2, 0], [1, 0, 3, 3], [2, 2, 0, 0]]])
    s = rs.contrast(data)
    assert s["strata"] == 2 and s["lift"] == pytest.approx((0.5 - 0.75) / 1.75)
    assert rs.contrast(data[:, 2:])["lift"] is None
    assert rs.bootstrap(np.tile(data, (8, 1, 1)))["family"] == pytest.approx([s["lift"]] * 2)


def test_nearby_and_cooldown():
    f = pd.DataFrame(
        {
            "i": [2, 2, 2, 3, 4, 5],
            "symbol": list("ABCAAA"),
            "j": [0, 1, 2, 0, 0, 0],
            "rank": [7, 8, 6, 5, 6, 8],
            "alert": [True, False, False, True, True, True],
            "hit": [True, True, False, False, True, False],
        }
    )
    assert rs.cooldown(f).index.tolist() == [0, 1, 2, 5]
    assert rs.nearby(f).iloc[0].tolist() == [2, 0, 2, 1]


def test_trade_asymmetry_and_unknown_support():
    p = np.array([0.05])
    q = np.array([0.01])
    assert rs.trade(p, q, False, 0)["gap_bp"] == pytest.approx(400)
    assert rs.trade(p, q, True, 10)["gap_bp"] == pytest.approx(10000 * (1.01 * 0.999 / 1.001 - 1.05))
    s = {
        "periods": [{"n": 20, "lift": 0.2}] * 4,
        "valid": 10000,
        "months": 64,
        "alerts": 83,
        "controls": 126,
        "matched": {"strata": 4, "lift": 0.15},
        "family": [0.01, 0.34],
        "suppressed": {"lift": 0.1},
    }
    assert rs.verdict(s)[0] == "PROMISING"
    s["family"] = [-0.20, 0.05]
    assert rs.verdict(s)[0] == "REJECTED_FOR_MINIMUM"
    s["alerts"] = 25
    assert rs.verdict(s)[0] == "INCONCLUSIVE"
