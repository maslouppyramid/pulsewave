import numpy as np
import pandas as pd
import pytest

from backend.research import stock_strength as s


def test_roster_boundaries():
    splits = {"dev": ["A", "B", "C"], "holdout": ["C"]}
    assert s.roster({"Q": ["A", "B"]}, splits) == {"A": "Q", "B": "Q"}
    for bad in [{"Q": ["A", "C"]}, {"Q": ["A"]}, {"Q": ["A", "B"], "Z": ["B", "A"]}]:
        with pytest.raises(ValueError):
            s.roster(bad, splits)


def test_alert_reset_and_spacing():
    x = pd.DataFrame(False, index=range(50), columns=["S"])
    x.iloc[[0, 1, 3, 20, 21, 23, 44]] = True
    assert np.flatnonzero(s.onsets(x)).tolist() == [0, 23, 44]


def test_breakout_needs_unconfirmed_price_and_relative_high():
    p = pd.DataFrame({"A": [10.0] * 100})
    b = p.copy()
    p.iloc[-1] = 9
    b.iloc[-1] = 8
    m, _ = s.conditions(p, b * 1.25, b)
    assert m["Breakout"].iloc[-1, 0]
    p.iloc[-1] = 10
    assert not s.conditions(p, b, b)[0]["Breakout"].iloc[-1, 0]


def test_persistent_and_fade():
    p = pd.DataFrame({"A": np.arange(1.0, 101.0)})
    b = p * 0 + 1
    p.iloc[-1] = 37
    m, ctrl = s.conditions(p, b, b)
    assert m["Persistent"].iloc[-2, 0] and m["Fade"].iloc[-1, 0]
    assert not m["Industry"].iloc[-1, 0] and not ctrl["Fade"].iloc[-1, 0]
    p.iloc[-22] = 1
    assert not s.conditions(p, b, b)[0]["Fade"].iloc[-1, 0]


def test_clock_friction_and_no_partial_labels():
    t = pd.bdate_range("2016", periods=90)
    c = pd.DataFrame(100.0, index=t, columns=["A", "B", "SPY", "G"])
    o = c.copy()
    c.loc[t[64], "A"] = 200
    c.loc[t[85], "A"] = 110
    o.loc[t[65], "A"] = 90
    c.loc[t[86], "A"] = 300
    rows = pd.DataFrame(
        [[r, 64, "2016-03-31", "A", "G", "B"] for r in ["Market", "Fade"]],
        columns=["rule", "i", "date", "stock", "industry", "peer"],
    )
    e = s.outcomes(c, o, rows, 21)
    assert e.gap.iloc[0] == pytest.approx(110 / 90 * 0.999 / 1.001 - 1)
    assert e.gap.iloc[1] == pytest.approx(0.999 / 1.001 - 110 / 90)
    assert e.entry.iloc[0] == str(t[65].date()) and e.exit.iloc[0] == str(t[85].date())
    assert s.outcomes(c, o, rows, 63).empty


def test_future_prices_do_not_change_triggers_or_match():
    rng = np.random.default_rng(95)
    x = pd.DataFrame(
        np.exp(rng.normal(0, 0.01, (400, 5)).cumsum(axis=0)),
        index=pd.bdate_range("2015-08", periods=400),
        columns=["A", "B", "C", "SPY", "ETF"],
    )
    names = {k: "ETF" for k in "ABC"}

    def past():
        a = s.signals(x, names)
        return a[a.i < 300].reset_index(drop=True)

    a = past()
    assert len(a) > 0 and (a.stock != a.peer).all()
    x.iloc[300:] *= 2
    pd.testing.assert_frame_equal(a, past())


def test_decisions_obey_minimums():
    r = {
        "n": 300,
        "stocks": 30,
        "months": 80,
        "periods": [{"n": 50, "gap": 0.01}] * 4,
        "gap": 0.007,
        "adjusted": [0.001, 0.011],
        "pair_gap": 0.003,
        "high_cost": 0.004,
    }
    assert s.decision(r) == "RESEARCH_LEAD"
    assert s.decision({**r, "adjusted": [-0.01, 0.004]}) == "REJECTED_FOR_MINIMUM"
    assert s.decision({**r, "stocks": 10, "adjusted": [-0.01, 0.004]}) == "INCONCLUSIVE"
