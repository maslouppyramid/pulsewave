import numpy as np
import pandas as pd
import pytest

from backend.research import rank_drivers as study


def test_symmetric_attribution_and_offset():
    assert study.split(10, 10, 7, 7) == (3, 0)
    assert study.split(10, 7, 10, 7) == (0, 3)
    assert study.split(10, 9, 9, 7) == (1.5, 1.5)
    assert study.split(10, 12, 5, 7) == (5, -2)


@pytest.mark.parametrize(
    "inputs,expected",
    [
        ((2, 1, 0.04, 0.01, 0, 0), "Fresh"),
        ((2, 1, -0.02, -0.03, 0, 0), "Defensive"),
        ((1, 2, 0.08, 0, 0.01, 0.03), "Expiry"),
        ((1, 1, 0.05, 0.03, -0.05, 0), "Mixed"),
        ((2, 1, 0, -0.01, -0.05, 0), "Mixed"),
        ((2, 1, 0.02, 0.03, -0.05, 0), "Mixed"),
        ((1, 2, 0.02, 0.01, 0.03, 0.02), "Mixed"),
    ],
)
def test_driver_boundaries(inputs, expected):
    assert study.label(*inputs) == expected


def test_no_future_leak_and_common_peer_loss():
    dates = pd.date_range("2000-01-31", periods=18, freq="ME")
    p = pd.DataFrame(100.0, index=dates, columns=list("ABCDEFGHIJ"))
    p.iloc[12] = np.arange(110, 100, -1)
    p.iloc[13, -1] = 105.5
    p.iloc[13, :-1] = np.arange(110, 101, -1)
    v = p * 10
    ranks = study.rs.monthly(p, v)[0]

    def first():
        return study.drivers(p, v, study.rs.monthly(p, v)[0]).iloc[0]

    assert ranks.iloc[1, -1] == 10
    row = first()
    assert (row.group, row.new, row.expiry) == ("Fresh", 4, 0)
    p.iloc[14:, -1] = 1.0
    pd.testing.assert_series_equal(first(), row)
    v.iloc[2, 0] = 0
    assert first().group == "Unmatched"


def test_same_rank_contrast_uses_only_crossers():
    r = pd.DataFrame(
        {"A": [12, 11, 8, 3, 1, 1, 1], "B": [13, 12, 11, 8, 7, 6, 5], "C": [8] * 7},
        index=pd.date_range("2000-01-31", periods=7, freq="ME"),
    )
    tags = pd.DataFrame(
        {"i": [2, 3], "j": [0, 1], "symbol": ["A", "B"], "group": ["Fresh", "Mixed"], "old": [-0.1, -0.2]}
    )
    y = {3: r * 0.01}
    s, _ = study.score(r, tags, y)
    assert s["groups"]["Fresh"]["controls"] == 1
    assert s["groups"]["Fresh"]["matched"]["lift"] == 1
    assert s["groups"]["Defensive"]["matched"]["lift"] is None
