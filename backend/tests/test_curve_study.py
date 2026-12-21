import json

import numpy as np
import pytest
from scipy.special import ndtr

from backend.research import curve_study as c


def synthetic():
    # Artificial yields and dates to exercise the clock without scoring historical data.
    rng = np.random.default_rng(71)
    dates = [
        ("1968-01", "1969-01"),
        ("1972-01", "1973-01"),
        ("1980-02", "1981-03"),
        ("1988-10", "1989-03"),
        ("1999-01", "1999-08"),
        ("2009-10", "2010-06"),
        ("2019-11", "2020-04"),
    ]
    turns = []
    for a, b in dates:
        for m, k in [(a, "peak"), (b, "trough")]:
            turns.append({"turn": m, "kind": k, "announced": c.target(m) + "-01" if m >= "1980" else None})
    return {
        "turns": turns,
        "initial_history": {m: rng.normal() for m in c.months("1962-01", "1981-12")},
        "monthly_means": {m: rng.normal() for m in c.months("1982-01", "2026-11")},
    }


def test_inclusive_trough_exclusive_peak():
    x = synthetic()["turns"]
    assert [c.recession(m, x) for m in ["1988-10", "1988-11", "1989-03", "1989-04"]] == [0, 1, 1, 0]
    assert c.settled("1989-09", x)[0] == "1981-03"
    assert c.settled("1989-10", x)[0] == "1988-10"
    assert c.settled("1990-02", x)[0] == "1988-10"
    assert c.settled("1990-03", x)[0] == "1989-03"
    assert c.target("2000-12") == "2001-12"


def test_future_data_and_unpublished_turns_cannot_change_predictions():
    d = synthetic()
    a = c.forecasts(d)
    d["turns"][6]["turn"] = "1988-04"
    d["monthly_means"]["1989-10"] = 8
    b = c.forecasts(d)
    before = [(x, y) for x, y in zip(a, b) if x["origin"] < "1989-10"]
    assert any(x["actual"] != y["actual"] for x, y in before)
    assert all(x["forecast"] == y["forecast"] and x["baseline"] == y["baseline"] for x, y in before)
    assert a[0]["target"] == "1983-01" and a[-1]["target"] == "2026-11"
    assert all(r["last_announcement"][:7] <= r["origin"] for r in a)
    del d["monthly_means"]["2020-04"]
    with pytest.raises(ValueError):
        c.forecasts(d)


def test_probit_known_solution_and_support():
    a, b = c.fit([-1] * 4 + [1] * 4, [1, 1, 1, 0, 1, 0, 0, 0])
    assert ndtr(a - b) == pytest.approx(0.75)
    assert ndtr(a + b) == pytest.approx(0.25)
    with pytest.raises(ValueError):
        c.fit([0, 1], [0, 0])


def test_runs_and_alarm_denominators():
    rows = [{"inverted": bool(x), "actual": y} for x, y in [(1, 0), (1, 1), (0, 1), (1, 0), (0, 0)]]
    w = c.warnings(rows)
    assert w["runs"] == 2 and w["matched_runs"] == 1
    assert w["precision"] == 1 / 3 and w["recall"] == 0.5 and w["false_positive_rate"] == 2 / 3
    assert c.warnings(rows[-1:])["recall"] is None


def test_end_to_end_with_synthetic_prices():
    p = c.plan()
    scores, audit = c.evaluate(synthetic(), p)
    json.dumps(scores, allow_nan=False)
    assert len(audit) == 527 and sum(x["n"] for x in scores["calibration"].values()) == 448
    assert scores["provisional"]["n"] == 79 and scores["bootstrap"]["valid"] == 5000
    scores["pooled"]["skill"] = 0.02
    scores["pooled"]["recession"]["forecast"] = 0.6
    for block in scores["blocks"].values():
        block["skill"] = 0.02
    scores["bootstrap"]["ci95"] = [0.001, 0.04]
    assert c.decide(scores, p) == "PROMISING"
    scores["bootstrap"]["ci95"] = [-0.01, 0.04]
    assert c.decide(scores, p) == "INCONCLUSIVE"
    scores["bootstrap"]["ci95"] = [-0.01, 0.009]
    assert c.decide(scores, p) == "REJECTED_FOR_MINIMUM"
    scores["min_contractions"] = 1
    assert c.decide(scores, p) == "INCONCLUSIVE"
