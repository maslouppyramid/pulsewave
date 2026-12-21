import json

import numpy as np
import pytest

from backend.research import credit_study as c


def artificial():
    rng = np.random.default_rng(42)
    turns = []
    for a, b in [
        ("1974-02", "1974-11"),
        ("1979-12", "1980-04"),
        ("1981-01", "1982-11"),
        ("1989-03", "1989-10"),
        ("1998-09", "1999-05"),
        ("2008-01", "2009-12"),
        ("2019-10", "2020-04"),
    ]:
        for kind, t in [("peak", a), ("trough", b)]:
            turns.append({"kind": kind, "turn": t, "announced": c.tools.target(t) + "-01"})
    return {"turns": turns, "ebp": {k: rng.normal() for k in c.tools.months("1973-01", "2026-11")}}


def test_onset_edges_and_lead():
    starts = c.onsets([{"turn": "1999-12", "kind": "peak"}, {"turn": "2000-10", "kind": "trough"}])
    assert starts == ["2000-01"]
    assert c.event("1998-12", starts) is None
    assert c.event("1999-01", starts) == c.event("1999-12", starts) == "2000-01"
    assert c.event("2000-01", starts) is None
    rows = [
        {"onset": starts[0], "actual": 1, "origin": k, "alert": i in (0, 2), "forecast": 0.2, "baseline": 0.1}
        for i, k in enumerate(c.tools.months("1999-01", "1999-12"))
    ]
    assert c.episodes(rows)[0]["lead"] == 12
    assert c.warnings(rows)["matched_runs"] == 2
    assert c.warnings(rows)["false_positive_rate"] is None


def test_timing():
    d = artificial()
    a = c.forecasts(d, 1)
    d["turns"][6]["turn"] = "1988-10"
    d["ebp"]["1990-02"] += 20
    b = c.forecasts(d, 1)
    before = [(x, y) for x, y in zip(a, b) if x["origin"] <= "1990-02"]
    assert any(x["actual"] != y["actual"] for x, y in before)
    assert all(x["forecast"] == y["forecast"] and x["threshold"] == y["threshold"] for x, y in before)
    assert a[0]["reading_month"] == "1983-12"
    assert a[0]["training_n"] == 106
    assert all(x["last_announcement"][:7] <= x["origin"] for x in a)
    assert c.forecasts(d, 2)[0]["reading_month"] == "1983-11"


def test_invalid_source(tmp_path):
    path = tmp_path / "input.csv"
    path.write_text("date,ebp\n1973-01-01,0.5\n1973-01-01,0.7\n")
    with pytest.raises(ValueError, match="date"):
        c.data.premium(path)


def test_synthetic_and_decisions():
    p = c.plan()
    s, a = c.evaluate(artificial(), p)
    json.dumps(s, allow_nan=False)
    assert len(a) == 1006 and s["provisional"]["n"] == 79 and s["pooled"]["positive"]["n"] == 48
    assert s["bootstrap"]["valid"] == 5000 and sum(g["n"] for g in s["calibration"].values()) == 503
    for g in [s["pooled"], *s["blocks"].values()]:
        g["skill"] = 0.03
    s["pooled"]["positive"]["forecast"] = 0.9
    s["bootstrap"]["ci95"] = [0.01, 0.04]
    assert c.decide(s, p) == "PROMISING_RETROSPECTIVE"
    s["bootstrap"]["ci95"] = [-0.02, 0.04]
    assert c.decide(s, p) == "INCONCLUSIVE"
    s["bootstrap"]["ci95"] = [-0.04, 0.009]
    assert c.decide(s, p) == "REJECTED_FOR_MINIMUM"
    s["min_training"] = 60
    assert c.decide(s, p) == "INCONCLUSIVE"
