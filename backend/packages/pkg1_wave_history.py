"""Chronological Multi-Cycle Elliott Wave History Parser for Package 1.

Walks left-to-right across all ZigZag pivots in a ticker's history, segmenting
completed past cycles (Bullish 1-5 Impulses, A-B-C Corrections, Complex W-X-Y,
3-Wave Advances, and Invalidated W1-W2 attempts) up to the origin of the current
active cycle so the entire chart is labeled and auditable.
"""

from __future__ import annotations

import math
from typing import Any

import pandas as pd


def _log_retrace(start_p: float, end_p: float, test_p: float, use_log: bool) -> float:
    if use_log and start_p > 0 and end_p > 0 and test_p > 0:
        denom = math.log(end_p) - math.log(start_p)
        if abs(denom) < 1e-9:
            return 0.0
        return float((math.log(end_p) - math.log(test_p)) / denom)
    denom = end_p - start_p
    if abs(denom) < 1e-9:
        return 0.0
    return float((end_p - test_p) / denom)


def _wave_len(p1: float, p2: float, use_log: bool) -> float:
    if use_log and p1 > 0 and p2 > 0:
        return abs(math.log(p2) - math.log(p1))
    return abs(p2 - p1)


def parse_historical_wave_cycles(
    pivots: list[Any],
    df: pd.DataFrame,
    active_start_idx: int | None,
    use_log: bool,
    allow_diagonal_overlap: bool,
) -> dict[str, Any]:
    """Segment historical pivots (before active_start_idx) into labeled Elliott Wave cycles.

    Returns:
      - past_markers: muted Lightweight Charts markers for all historical pivots
      - past_zigzag: ZigZag coordinates up to active_start_idx (rendered in muted slate)
      - cycles: structured chronological list of completed/invalidated historical cycles
    """
    if not pivots:
        return {"past_markers": [], "past_zigzag": [], "cycles": []}

    # Determine cutoff index in pivots list where the active right-edge cycle begins
    cut_pos = len(pivots)
    if active_start_idx is not None:
        for idx, p in enumerate(pivots):
            if p.idx >= active_start_idx:
                cut_pos = idx
                break

    # Include the boundary pivot (cut_pos) as the endpoint of the final past cycle
    hist_pivots = pivots[: min(len(pivots), cut_pos + 1)]
    if len(hist_pivots) < 2:
        return {"past_markers": [], "past_zigzag": [], "cycles": []}

    past_zigzag = [{"time": p.date, "value": round(p.price, 4)} for p in hist_pivots]

    labeled: dict[int, tuple[Any, str, str]] = {}  # pivot_list_idx -> (pivot, label, color)
    cycles: list[dict[str, Any]] = []
    cycle_num = 0

    i = 0
    n = len(hist_pivots)

    while i < n - 1:
        p0 = hist_pivots[i]

        # ------------------------------------------------------------------
        # Case A: Origin is a Pivot LOW -> check Bullish 5-wave / 3-wave / Failed W1-W2
        # ------------------------------------------------------------------
        if p0.kind == "low":
            # Try full 5-wave bullish impulse: p0(L)->p1(H)->p2(L)->p3(H)->p4(L)->p5(H)
            if i + 5 < n:
                p1, p2, p3, p4, p5 = (
                    hist_pivots[i + 1],
                    hist_pivots[i + 2],
                    hist_pivots[i + 3],
                    hist_pivots[i + 4],
                    hist_pivots[i + 5],
                )
                w2_ok = p2.price > p0.price
                w3_breaks_w1 = p3.price > p1.price
                w4_ok = (p4.price > p2.price) and (allow_diagonal_overlap or p4.price >= p1.price)
                w5_high = p5.price >= p3.price * 0.96
                if w2_ok and w3_breaks_w1 and w4_ok and w5_high:
                    len1 = _wave_len(p0.price, p1.price, use_log)
                    len3 = _wave_len(p2.price, p3.price, use_log)
                    len5 = _wave_len(p4.price, p5.price, use_log)
                    w3_not_shortest = not (len3 < len1 and len3 < len5)
                    w2_ret = _log_retrace(p0.price, p1.price, p2.price, use_log)
                    w4_ret = _log_retrace(p2.price, p3.price, p4.price, use_log)
                    w3_ratio = (len3 / len1) if len1 > 1e-9 else 0.0
                    rules_ok = int(w2_ok) + int(w3_not_shortest) + int(w4_ok)

                    cycle_num += 1
                    chg_pct = (p5.price / p0.price - 1.0) * 100.0
                    cycles.append(
                        {
                            "cycle_id": cycle_num,
                            "kind": "impulse_5",
                            "label": "Bullish 1–5 Impulse" + (" (Diagonal)" if p4.price < p1.price else ""),
                            "start_date": p0.date,
                            "end_date": p5.date,
                            "start_price": round(p0.price, 2),
                            "end_price": round(p5.price, 2),
                            "change_pct": round(chg_pct, 1),
                            "rules_passed": rules_ok,
                            "rules_total": 3,
                            "fib_summary": f"W2 {w2_ret*100:.0f}% · W3 {w3_ratio:.2f}x · W4 {w4_ret*100:.0f}%",
                            "status": "completed",
                        }
                    )
                    for offset, lbl in ((0, "0"), (1, "1"), (2, "2"), (3, "3"), (4, "4"), (5, "5")):
                        if i + offset < cut_pos:
                            labeled[i + offset] = (hist_pivots[i + offset], lbl, "#64748b")
                    i += 5
                    continue

            # Try 3-wave bullish advance (0->a->b->c up)
            if i + 3 < n:
                p1, p2, p3 = hist_pivots[i + 1], hist_pivots[i + 2], hist_pivots[i + 3]
                if p2.price > p0.price and p3.price > p1.price:
                    w2_ret = _log_retrace(p0.price, p1.price, p2.price, use_log)
                    cycle_num += 1
                    chg_pct = (p3.price / p0.price - 1.0) * 100.0
                    cycles.append(
                        {
                            "cycle_id": cycle_num,
                            "kind": "advance_3",
                            "label": "3-Wave Advance (A–B–C Up)",
                            "start_date": p0.date,
                            "end_date": p3.date,
                            "start_price": round(p0.price, 2),
                            "end_price": round(p3.price, 2),
                            "change_pct": round(chg_pct, 1),
                            "rules_passed": 2,
                            "rules_total": 3,
                            "fib_summary": f"Pullback {w2_ret*100:.0f}% · Stopped after 3 waves",
                            "status": "completed",
                        }
                    )
                    for offset, lbl in ((0, "0"), (1, "(a)"), (2, "(b)"), (3, "(c)")):
                        if i + offset < cut_pos:
                            labeled[i + offset] = (hist_pivots[i + offset], lbl, "#64748b")
                    i += 3
                    continue

            # Check failed Wave 1 -> Wave 2 break below origin (p0 -> p1 -> p2 <= p0)
            if i + 2 < n:
                p1, p2 = hist_pivots[i + 1], hist_pivots[i + 2]
                if p2.price <= p0.price:
                    cycle_num += 1
                    chg_pct = (p2.price / p0.price - 1.0) * 100.0
                    cycles.append(
                        {
                            "cycle_id": cycle_num,
                            "kind": "failed_w1",
                            "label": "Failed W1 Attempt (Invalidated)",
                            "start_date": p0.date,
                            "end_date": p2.date,
                            "start_price": round(p0.price, 2),
                            "end_price": round(p2.price, 2),
                            "change_pct": round(chg_pct, 1),
                            "rules_passed": 0,
                            "rules_total": 1,
                            "fib_summary": f"Bounce to ${p1.price:.2f} broke origin ${p0.price:.2f}",
                            "status": "invalidated",
                        }
                    )
                    if i < cut_pos:
                        labeled[i] = (p0, "0", "#64748b")
                    if i + 1 < cut_pos:
                        labeled[i + 1] = (p1, "1✗", "#94a3b8")
                    i += 2
                    continue

            # Single upward swing into next high
            p1 = hist_pivots[i + 1]
            if i < cut_pos:
                labeled[i] = (p0, "0", "#64748b")
            if i + 1 < cut_pos:
                labeled[i + 1] = (p1, "1", "#64748b")
            i += 1
            continue

        # ------------------------------------------------------------------
        # Case B: Origin is a Pivot HIGH -> check W-X-Y or A-B-C Correction
        # ------------------------------------------------------------------
        if p0.kind == "high":
            # Try Complex W-X-Y (5 downward legs: H0->A->B->W(C)->X->Y)
            if i + 5 < n:
                pa, pb, pw, px, py = (
                    hist_pivots[i + 1],
                    hist_pivots[i + 2],
                    hist_pivots[i + 3],
                    hist_pivots[i + 4],
                    hist_pivots[i + 5],
                )
                if (
                    pa.price < p0.price
                    and pb.price > pa.price
                    and pb.price < p0.price * 1.05
                    and pw.price < pa.price
                    and px.price > pw.price
                    and px.price < pb.price
                    and py.price <= pw.price * 1.03
                ):
                    cycle_num += 1
                    chg_pct = (py.price / p0.price - 1.0) * 100.0
                    cycles.append(
                        {
                            "cycle_id": cycle_num,
                            "kind": "complex_wxy",
                            "label": "Complex W–X–Y Correction",
                            "start_date": p0.date,
                            "end_date": py.date,
                            "start_price": round(p0.price, 2),
                            "end_price": round(py.price, 2),
                            "change_pct": round(chg_pct, 1),
                            "rules_passed": 3,
                            "rules_total": 3,
                            "fib_summary": f"A–B–W (${pw.price:.2f}) -> X (${px.price:.2f}) -> Y (${py.price:.2f})",
                            "status": "completed",
                        }
                    )
                    for offset, lbl in ((1, "A"), (2, "B"), (3, "W"), (4, "X"), (5, "Y")):
                        if i + offset < cut_pos:
                            labeled[i + offset] = (hist_pivots[i + offset], lbl, "#78716c")
                    i += 5
                    continue

            # Try 3-leg A-B-C Correction (H0->A->B->C)
            if i + 3 < n:
                pa, pb, pc = hist_pivots[i + 1], hist_pivots[i + 2], hist_pivots[i + 3]
                if pa.price < p0.price and pb.price > pa.price and pb.price < p0.price * 1.38 and pc.price < pb.price:
                    b_ret = _log_retrace(p0.price, pa.price, pb.price, use_log)
                    if b_ret > 1.05:
                        ctype = "Expanded Flat (A–B–C)" if pc.price < pa.price else "Running Flat (A–B–C)"
                    elif b_ret >= 0.85:
                        ctype = "Regular Flat (A–B–C)"
                    else:
                        ctype = "Zigzag Correction (A–B–C)"
                    cycle_num += 1
                    chg_pct = (pc.price / p0.price - 1.0) * 100.0
                    cycles.append(
                        {
                            "cycle_id": cycle_num,
                            "kind": "correction_abc",
                            "label": ctype,
                            "start_date": p0.date,
                            "end_date": pc.date,
                            "start_price": round(p0.price, 2),
                            "end_price": round(pc.price, 2),
                            "change_pct": round(chg_pct, 1),
                            "rules_passed": 3,
                            "rules_total": 3,
                            "fib_summary": f"Wave B retraced {b_ret*100:.0f}% of A -> C @ ${pc.price:.2f}",
                            "status": "completed",
                        }
                    )
                    for offset, lbl in ((1, "A"), (2, "B"), (3, "C")):
                        if i + offset < cut_pos:
                            labeled[i + offset] = (hist_pivots[i + offset], lbl, "#78716c")
                    i += 3
                    continue

            # Single downward leg
            pa = hist_pivots[i + 1]
            if i + 1 < cut_pos:
                labeled[i + 1] = (pa, "A", "#78716c")
            i += 1

    past_markers: list[dict[str, Any]] = []
    for k in sorted(labeled.keys()):
        piv, lbl, col = labeled[k]
        is_high = piv.kind == "high"
        past_markers.append(
            {
                "time": piv.date,
                "position": "aboveBar" if is_high else "belowBar",
                "color": col,
                "shape": "circle",
                "text": lbl,
            }
        )

    _ = df
    return {
        "past_markers": past_markers,
        "past_zigzag": past_zigzag,
        "cycles": cycles,
    }
