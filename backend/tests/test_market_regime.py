import numpy as np
import pandas as pd
import pytest

from backend.research.market_package import diagnostic
from backend.research.market_regime import (
    breadth,
    evidence,
    interval,
    outcomes,
    sample,
    simulate,
    sources,
    verdict,
)


def bars():
    index = pd.bdate_range("2011-01-03", periods=750)
    values = np.exp(np.random.default_rng(74).normal(0, 0.01, len(index)).cumsum()) * 100
    return pd.DataFrame({"adjOpen": values * 0.998, "adjClose": values}, index=index)


def test_market_causality_warmup_and_cutoff():
    b = bars()
    old = evidence(b, b, b)
    altered = b.copy()
    altered.iloc[501:] *= 0.55
    pd.testing.assert_frame_equal(evidence(altered, altered, altered).iloc[:501], old.iloc[:501])
    assert old.elevated.iloc[:272].isna().all()
    assert old.cutoff.iloc[272] == pytest.approx(old.vol20.iloc[20:272].quantile(0.75))
    assert old.trend252.iloc[:252].isna().all()
    assert old.IWM_lag.iloc[63:].eq(0).all()
    assert evidence(b, b.iloc[:-1], b).QQQ_lag.isna().iloc[-1]


def test_forward_index_and_purge():
    b = bars()
    b.loc[:, :] = 100.0
    b.iloc[0, 1] = 75
    b.iloc[1, 0] = 110
    b.iloc[21, 1] = 80
    o = outcomes(b, 20)
    assert o.iloc[0].loss == 1 and o.iloc[0].forward == pytest.approx(100 * (100 / 110 - 1))
    b.iloc[1, 0] = 100
    assert outcomes(b, 20).loss.iloc[0] == 0
    assert outcomes(b, 20).loss.iloc[1] == 1
    assert outcomes(b, 20).loss.iloc[-20:].isna().all()
    part = sample(b, evidence(b, b, b), (2011, 2011), 20)
    assert part.index[-1] == b.loc["2011"].index[-21]


def test_breadth_eligibility_and_missing_sessions():
    p = pd.DataFrame({i: np.arange(51.0) for i in range(51)})
    p.iloc[1, :2] = np.nan
    assert breadth(p)[0].isna().all()
    p.iloc[1, 0] = 1
    state, count, share = breadth(p)
    assert state.iloc[-1] == 0 and count.iloc[-1] == 50 and share.iloc[-1] == 1


def test_return_and_costs_include_liquidation():
    sim = simulate([0.05, 0.0], [1.0, 1.0], 5)
    end = 1.05 * (1 - 0.0005) / (1 + 0.0005)
    assert sim["cagr_pct"] == pytest.approx(100 * (end**126 - 1))
    assert simulate([-0.05, 0.1], [1.0, 0.0], 0)["max_dd_pct"] == pytest.approx(-5.0)
    assert simulate([-0.05, 0.1], [0.5, 0.5], 0)["one_way_turnover_per_year"] > 126


def test_bootstrap_and_decision():
    f = pd.DataFrame({"elevated": [0, 1] * 200, "loss": [0.0, 1.0] * 200})
    r = interval([f], "elevated", 20)
    assert r["ci95"] == pytest.approx([100, 100])
    discovery = {"risk_gap": 2}
    risk = {
        "risk_gap": 6,
        "on": {"n": 250},
        "off": {"n": 250},
        "ci95": [1, 10],
        "periods": {i: {"risk_gap": 1} for i in range(3)},
    }
    assert verdict(discovery, risk) == "RISK_ANNOTATION_CANDIDATE"
    assert verdict(discovery, {**risk, "ci95": [-1, 10]}) == "DID_NOT_PASS"
    assert verdict({"risk_gap": 0}, risk) == "DISCOVERY_REJECTED"
    assert verdict(discovery, {**risk, "on": {"n": 199}}) == "INCONCLUSIVE"


def test_protect_split_and_snapshot(tmp_path):
    fake = tmp_path / "inventory.csv"
    fake.write_text("unexpected")
    with pytest.raises(ValueError, match="inventory"):
        sources(fake, False)
    with pytest.raises(ValueError, match="frozen"):
        diagnostic({"TLT": None}, tmp_path, None)
