"""Behavior of the map shipped to the dashboard. No return labels or orders."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from backend.packages.pkg1_map import Mapper, _child, _groups, _labels, classify
from backend.packages.pkg1_map_core import Pivot


def outline(values):
    high = [x + 1 for x in values]
    low = [x - 1 for x in values]
    points = []
    for i, value in enumerate(values):
        is_high = (values[0] > values[1]) != bool(i % 2)
        (high if is_high else low)[i] = value
        points.append(Pivot(i, f"2026-01-{i + 1:02}", value, "high" if is_high else "low"))
    return points, SimpleNamespace(high=high, low=low)


@pytest.mark.parametrize("values,limit", [([30, 16, 26, 5], 16), ([5, 19, 9, 30], 19)])
def test_same_anchors_retain_both_counts_until_a_later_overlap(values, limit):
    p, w = outline(values)
    names, why = classify(p, w)
    assert names == ["impulse", "zigzag"] and not why
    assert _labels(names, 3) == ["1/A", "2/B", "3/C"]
    names, why = classify(p, w, after=[limit])
    assert names == ["zigzag"] and "Wave 4" in why
    assert classify(p, w)[0] == ["impulse", "zigzag"]


def test_geometry_and_roles():
    for levels in ([10, 20, 14, 32, 23, 40], [40, 30, 36, 18, 27, 10]):
        assert classify(*outline(levels))[0] == ["impulse"]
    assert not classify(*outline([10, 25, 20, 30, 26, 50]))[0]  # third shortest
    assert not classify(*outline([10, 20, 15, 32, 20, 40]))[0]  # overlap
    assert not classify(*outline([10, 20, 15, 32, 26, 30]))[0]  # truncated
    assert classify(*outline([10, 20, 9, 24]))[0] == ["expanded_flat"]
    assert classify(*outline([10, 21, 15, 24, 19, 25]), diagonal=True)[0] == ["contracting_diagonal"]
    assert not classify(*outline([10, 21, 15, 24, 19, 25]))[0]
    assert classify(*outline([10, 25, 12, 23, 14, 19]))[0] == ["triangle"]
    assert not classify(*outline([10, 25]))[0]


def test_no_slicing_to_hide_an_interior_extreme():
    pts = [Pivot(0, "01", 5, "low"), Pivot(2, "03", 20, "high"), Pivot(3, "04", 12, "low")]
    assert not classify(pts, SimpleNamespace(high=[7, 22, 20, 15], low=[5, 11, 18, 12]))[0]
    assert _groups(list(range(13)), {2, 5, 8}, {0, 5}) == [(0, 5), (5, 8), (8, 12)]
    assert _groups(list(range(13)), set(), set()) == [(0, 12)]


def test_full_child_only():
    p, _ = outline([10, 20, 14, 32, 23, 40])
    turns = [{"time": x.date, "kind": x.kind, "price": x.price, "label": ""} for x in p[1:-1]]
    child = _child(p[0], p[-1], turns, [], "5", "1/A")
    assert child["subdivision"]["indices"] == list(range(6))
    assert [x["label"] for x in child["points"]] == ["", "1", "2", "3", "4", ""]
    assert "indices" not in _child(p[0], p[-1], turns[:2], [], "5", "1/A")["subdivision"]
    assert "indices" not in _child(p[0], p[-1], turns, [], None, "")["subdivision"]


def bars():
    # Two full XNYS weeks; the first contains a Thursday holiday.
    dates = [
        "2026-11-23",
        "2026-11-24",
        "2026-11-25",
        "2026-11-27",
        "2026-11-30",
        "2026-12-01",
        "2026-12-02",
        "2026-12-03",
        "2026-12-04",
    ]
    d = [{"time": t, "high": 15, "low": 10, "close": 13} for t in dates]
    d[1]["high"] = 20
    d[-2]["low"] = 5
    w = [{"time": dates[3], "high": 20, "low": 10, "close": 13}, {"time": dates[-1], "high": 15, "low": 5, "close": 13}]
    return w, d, [Pivot(0, dates[3], 20, "high"), Pivot(1, dates[-1], 5, "low")]


def test_actual_sessions_not_friday_guess_and_partial_week_cannot_vote():
    w, d, p = bars()
    mapper = Mapper(w, d)
    assert [x.date for x in mapper.boundary(p)[0]] == ["2026-11-24", "2026-12-03"]
    assert mapper.map("medium")[0]["status"] == "unresolved"
    extra = [{"time": "2026-12-07", "high": 104, "low": 1, "close": 100}]
    assert mapper.map("medium") == Mapper(w, d + extra).map("medium")


def test_missing_tied_and_crossed_daily_wicks_fail_closed():
    w, d, p = bars()
    for bad in [d[:2] + d[3:], d[:-1]]:
        assert Mapper(w, bad, {"weekly": [r["time"] for r in w], "daily": [r["time"] for r in d]}).boundary(p)[2]
    tied = deepcopy(d)
    tied[2]["high"] = 20
    assert "share" in Mapper(w, tied).boundary(p)[1]
    d[2]["low"] = w[0]["low"] = 4
    assert "crosses" in Mapper(w, d).boundary(p)[1]


def test_overlap_keeps_an_earlier_correction_without_relaxing_wave_four():
    from backend.packages.pkg1_map import _split_overlap

    points, w = outline([30, 16, 26, 5, 19])
    assert _split_overlap(points, w, False)
    assert classify(points[:4], w, after=[19])[0] == ["zigzag"]
    points, w = outline([30, 16, 26, 5, 13])
    assert not _split_overlap(points, w, False)
    assert classify(points, w)[0] == ["impulse"]


def test_daily_followup_does_not_mutate_weekly_anchor():
    from backend.packages.pkg1_map import daily_move

    w, d, _ = bars()
    days = Mapper(w, d).days
    parent = {"anchors": [{"price": 20, "session": "2026-11-24", "kind": "high"}]}
    saved = deepcopy(parent)
    move = daily_move(parent, days, set(), 1, False)
    assert move["points"][-1]["time"] == d[-1]["time"]
    assert move["points"][-1]["anchor"] == "developing"
    assert not daily_move(parent, days, {4}, 1, False)
    assert parent == saved
