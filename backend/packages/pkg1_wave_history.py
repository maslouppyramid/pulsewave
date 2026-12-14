"""Two-Degree Nested Elliott Wave Structure & History Parser for Package 1.

Produces discrete, visually bounded Macro Wave Cycles (Primary degree: (I)-(V) / [A]-[C] / [W]-[X]-[Y])
with explicitly marked START / END boundaries, per-cycle historical Fibonacci zones, and
nested Subwaves (Intermediate degree: 1-5 inside motive legs, a-b-c inside corrective legs).
"""

from __future__ import annotations

import math
from typing import Any

import pandas as pd


def _fib_ret(start_p: float, end_p: float, ratio: float, use_log: bool) -> float:
    if use_log and start_p > 0 and end_p > 0:
        ls, le = math.log(start_p), math.log(end_p)
        return float(math.exp(le - ratio * (le - ls)))
    return float(end_p - ratio * (end_p - start_p))


def _fib_ext(p1: float, p2: float, p3: float, ratio: float, use_log: bool) -> float:
    if use_log and p1 > 0 and p2 > 0 and p3 > 0:
        return float(p3 * math.exp(ratio * (math.log(p2) - math.log(p1))))
    return float(p3 + ratio * (p2 - p1))


def _retrace_ratio(start_p: float, end_p: float, test_p: float, use_log: bool) -> float:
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


def _macro_label_for_active(lbl: str) -> str:
    """Convert raw right-edge wave labels to crisp Macro notation ((I)-(V), [A]-[C])."""
    mapping = {
        "0": "0",
        "1": "(I)",
        "2": "(II)",
        "2 (C)": "(II)",
        "3": "(III)",
        "4": "(IV)",
        "5": "(V)",
        "A": "[A]",
        "B": "[B]",
        "C": "[C]",
        "W (C)": "[W]",
        "X": "[X]",
        "Y": "[Y]",
    }
    return mapping.get(lbl, lbl)


def _extract_nested_subwaves(
    macro_points: list[dict[str, Any]],
    sub_pivots: list[Any],
) -> list[dict[str, Any]]:
    """Build nested subwave segments strictly bounded inside each consecutive Macro leg."""
    if len(macro_points) < 2 or not sub_pivots:
        return []

    subwave_legs: list[dict[str, Any]] = []
    motive_labels = {"(I)", "(III)", "(V)", "(A)", "(C)"}

    for k in range(len(macro_points) - 1):
        m_start = macro_points[k]
        m_end = macro_points[k + 1]
        s_date = m_start["time"]
        e_date = m_end["time"]
        is_motive = m_end["label"] in motive_labels

        # Strictly interior sub-pivots between m_start and m_end (excluding boundary dates)
        interior = [p for p in sub_pivots if s_date < p.date < e_date]
        if not interior:
            continue

        # Keep at most 5 clearest interior swings so subwaves stay legible
        if len(interior) > 5:
            # Preserve largest price-amplitude interior pivots in chronological order
            scored = []
            for idx_p, p in enumerate(interior):
                prev_p = interior[idx_p - 1].price if idx_p > 0 else m_start["price"]
                next_p = interior[idx_p + 1].price if idx_p + 1 < len(interior) else m_end["price"]
                amp = abs(p.price - prev_p) / max(prev_p, 1e-9) + abs(next_p - p.price) / max(p.price, 1e-9)
                scored.append((amp, idx_p, p))
            top_idxs = sorted(i for _, i, _ in sorted(scored, key=lambda x: x[0], reverse=True)[:5])
            interior = [interior[i] for i in top_idxs]

        # Enforce strictly alternating kinds relative to m_start
        cleaned: list[Any] = []
        last_kind = m_start["kind"]
        for p in interior:
            if p.kind == last_kind:
                if cleaned and (
                    (p.kind == "high" and p.price > cleaned[-1].price)
                    or (p.kind == "low" and p.price < cleaned[-1].price)
                ):
                    cleaned[-1] = p
            else:
                cleaned.append(p)
                last_kind = p.kind

        if not cleaned:
            continue

        # Assign subwave notation: 1-5 inside motive legs, a-b-c inside corrective legs
        sub_labels = ["1", "2", "3", "4", "5"] if is_motive else ["a", "b", "c", "d", "e"]
        pts: list[dict[str, Any]] = [
            {
                "time": s_date,
                "price": m_start["price"],
                "kind": m_start["kind"],
                "label": "",
                "is_vertex": True,
            }
        ]
        for idx_s, sp in enumerate(cleaned):
            pts.append(
                {
                    "time": sp.date,
                    "price": round(float(sp.price), 4),
                    "kind": sp.kind,
                    "label": sub_labels[min(idx_s, len(sub_labels) - 1)],
                    "is_vertex": False,
                }
            )
        pts.append(
            {
                "time": e_date,
                "price": m_end["price"],
                "kind": m_end["kind"],
                "label": "",
                "is_vertex": True,
            }
        )
        subwave_legs.append(
            {
                "parent_label": m_end["label"],
                "is_motive": is_motive,
                "points": pts,
            }
        )

    return subwave_legs


def _build_cycle_fib_zones(
    kind: str,
    macro_points: list[dict[str, Any]],
    start_date: str,
    end_date: str,
    use_log: bool,
) -> list[dict[str, Any]]:
    """Build historical time-bounded Fib zones for a completed cycle (shown when user isolates it)."""
    zones: list[dict[str, Any]] = []
    if kind in ("impulse_5", "advance_3") and len(macro_points) >= 3:
        p0, p1 = macro_points[0]["price"], macro_points[1]["price"]
        w2_618 = _fib_ret(p0, p1, 0.618, use_log)
        w2_786 = _fib_ret(p0, p1, 0.786, use_log)
        zones.append(
            {
                "label": "Historical W2 Fib (0.618–0.786)",
                "low": round(min(w2_786, w2_618), 2),
                "high": round(max(w2_786, w2_618), 2),
                "color": "rgba(16, 185, 129, 0.14)",
                "borderColor": "rgba(16, 185, 129, 0.6)",
                "kind": "support",
                "start_time": start_date,
                "end_time": end_date,
            }
        )
        p2 = macro_points[2]["price"]
        w3_1272 = _fib_ext(p0, p1, p2, 1.272, use_log)
        w3_1618 = _fib_ext(p0, p1, p2, 1.618, use_log)
        zones.append(
            {
                "label": "Historical W3 Target (1.272–1.618)",
                "low": round(min(w3_1272, w3_1618), 2),
                "high": round(max(w3_1272, w3_1618), 2),
                "color": "rgba(56, 189, 248, 0.12)",
                "borderColor": "rgba(56, 189, 248, 0.55)",
                "kind": "target",
                "start_time": start_date,
                "end_time": end_date,
            }
        )
    elif kind in ("correction_abc", "complex_wxy") and len(macro_points) >= 3:
        p0, pa = macro_points[0]["price"], macro_points[1]["price"]
        b_50 = _fib_ret(pa, p0, 0.50, use_log)
        b_786 = _fib_ret(pa, p0, 0.214, use_log)
        zones.append(
            {
                "label": "Historical [B] Retrace (0.50–0.786)",
                "low": round(min(b_50, b_786), 2),
                "high": round(max(b_50, b_786), 2),
                "color": "rgba(245, 158, 11, 0.14)",
                "borderColor": "rgba(245, 158, 11, 0.6)",
                "kind": "target",
                "start_time": start_date,
                "end_time": end_date,
            }
        )
    return zones


def build_two_degree_wave_structure(
    macro_pivots: list[Any],
    sub_pivots: list[Any],
    active_labeled_pivots: list[tuple[Any, str]],
    active_meta: dict[str, Any],
    df: pd.DataFrame,
    use_log: bool,
    allow_diagonal_overlap: bool,
    min_visible_date: str | None = None,
) -> dict[str, Any]:
    """Segment the entire chart into discrete Macro Cycles with nested Subwaves and Start/End anchors."""
    last_bar_date = df.index[-1].strftime("%Y-%m-%d")
    last_close = float(df["close"].iloc[-1])

    # Determine where the active right-edge structure begins
    active_start_date = active_labeled_pivots[0][0].date if active_labeled_pivots else None

    # Filter macro pivots strictly up to the active cycle's start date
    visible_macro = [
        p for p in macro_pivots if (min_visible_date is None or p.date >= min_visible_date)
    ]
    if active_start_date is not None:
        hist_macro = [p for p in visible_macro if p.date <= active_start_date]
        # Ensure the exact active_start pivot closes the final historical cycle cleanly
        if hist_macro and hist_macro[-1].date < active_start_date:
            hist_macro.append(active_labeled_pivots[0][0])
    else:
        hist_macro = list(visible_macro)

    # Deduplicate consecutive same-kind pivots if boundary pivot matched previous kind
    cleaned_hist: list[Any] = []
    for p in hist_macro:
        if not cleaned_hist:
            cleaned_hist.append(p)
        elif cleaned_hist[-1].kind == p.kind:
            if (p.kind == "high" and p.price >= cleaned_hist[-1].price) or (
                p.kind == "low" and p.price <= cleaned_hist[-1].price
            ):
                cleaned_hist[-1] = p
        else:
            cleaned_hist.append(p)

    cycles: list[dict[str, Any]] = []
    cycle_num = 0
    i = 0
    n = len(cleaned_hist)

    while i < n - 1:
        p0 = cleaned_hist[i]

        # Case A: Macro Origin is LOW -> Bullish 5-Wave Impulse / 3-Wave Advance / Failed W1
        if p0.kind == "low":
            if i + 5 < n:
                p1, p2, p3, p4, p5 = (
                    cleaned_hist[i + 1],
                    cleaned_hist[i + 2],
                    cleaned_hist[i + 3],
                    cleaned_hist[i + 4],
                    cleaned_hist[i + 5],
                )
                w2_ok = p2.price > p0.price
                w3_ok = p3.price > p1.price
                w4_ok = (p4.price > p2.price) and (allow_diagonal_overlap or p4.price >= p1.price)
                w5_ok = p5.price >= p3.price * 0.95
                if w2_ok and w3_ok and w4_ok and w5_ok:
                    len1 = _wave_len(p0.price, p1.price, use_log)
                    len3 = _wave_len(p2.price, p3.price, use_log)
                    len5 = _wave_len(p4.price, p5.price, use_log)
                    w3_not_short = not (len3 < len1 and len3 < len5)
                    w2_ret = _retrace_ratio(p0.price, p1.price, p2.price, use_log)
                    w4_ret = _retrace_ratio(p2.price, p3.price, p4.price, use_log)
                    w3_ratio = (len3 / len1) if len1 > 1e-9 else 0.0
                    chg = (p5.price / p0.price - 1.0) * 100.0
                    cycle_num += 1
                    pts = [
                        {"time": p0.date, "price": round(p0.price, 4), "kind": "low", "label": "0", "anchor": "start"},
                        {"time": p1.date, "price": round(p1.price, 4), "kind": "high", "label": "(I)"},
                        {"time": p2.date, "price": round(p2.price, 4), "kind": "low", "label": "(II)"},
                        {"time": p3.date, "price": round(p3.price, 4), "kind": "high", "label": "(III)"},
                        {"time": p4.date, "price": round(p4.price, 4), "kind": "low", "label": "(IV)"},
                        {"time": p5.date, "price": round(p5.price, 4), "kind": "high", "label": "(V)", "anchor": "end"},
                    ]
                    cycles.append(
                        {
                            "cycle_id": cycle_num,
                            "kind": "impulse_5",
                            "label": "Macro Impulse (I–V)" + (" · Diag" if p4.price < p1.price else ""),
                            "banner_label": f"C{cycle_num} · IMPULSE (I–V) {chg:+.0f}%",
                            "start_date": p0.date,
                            "end_date": p5.date,
                            "start_price": round(p0.price, 2),
                            "end_price": round(p5.price, 2),
                            "change_pct": round(chg, 1),
                            "rules_passed": int(w2_ok) + int(w3_not_short) + int(w4_ok),
                            "rules_total": 3,
                            "fib_summary": f"(II) {w2_ret*100:.0f}% · (III) {w3_ratio:.2f}x · (IV) {w4_ret*100:.0f}%",
                            "status": "completed",
                            "macro_points": pts,
                            "subwaves": _extract_nested_subwaves(pts, sub_pivots),
                            "fib_zones": _build_cycle_fib_zones("impulse_5", pts, p0.date, p5.date, use_log),
                        }
                    )
                    i += 5
                    continue

            if i + 3 < n:
                p1, p2, p3 = cleaned_hist[i + 1], cleaned_hist[i + 2], cleaned_hist[i + 3]
                if p2.price > p0.price and p3.price > p1.price:
                    w2_ret = _retrace_ratio(p0.price, p1.price, p2.price, use_log)
                    chg = (p3.price / p0.price - 1.0) * 100.0
                    cycle_num += 1
                    pts = [
                        {"time": p0.date, "price": round(p0.price, 4), "kind": "low", "label": "0", "anchor": "start"},
                        {"time": p1.date, "price": round(p1.price, 4), "kind": "high", "label": "(A)"},
                        {"time": p2.date, "price": round(p2.price, 4), "kind": "low", "label": "(B)"},
                        {"time": p3.date, "price": round(p3.price, 4), "kind": "high", "label": "(C)", "anchor": "end"},
                    ]
                    cycles.append(
                        {
                            "cycle_id": cycle_num,
                            "kind": "advance_3",
                            "label": "3-Wave Advance (A–B–C Up)",
                            "banner_label": f"C{cycle_num} · 3-WAVE UP {chg:+.0f}%",
                            "start_date": p0.date,
                            "end_date": p3.date,
                            "start_price": round(p0.price, 2),
                            "end_price": round(p3.price, 2),
                            "change_pct": round(chg, 1),
                            "rules_passed": 2,
                            "rules_total": 3,
                            "fib_summary": f"Pullback {w2_ret*100:.0f}% · Terminated after 3 legs",
                            "status": "completed",
                            "macro_points": pts,
                            "subwaves": _extract_nested_subwaves(pts, sub_pivots),
                            "fib_zones": _build_cycle_fib_zones("advance_3", pts, p0.date, p3.date, use_log),
                        }
                    )
                    i += 3
                    continue

            if i + 2 < n:
                p1, p2 = cleaned_hist[i + 1], cleaned_hist[i + 2]
                if p2.price <= p0.price:
                    chg = (p2.price / p0.price - 1.0) * 100.0
                    cycle_num += 1
                    pts = [
                        {"time": p0.date, "price": round(p0.price, 4), "kind": "low", "label": "0", "anchor": "start"},
                        {"time": p1.date, "price": round(p1.price, 4), "kind": "high", "label": "(I)✕"},
                        {"time": p2.date, "price": round(p2.price, 4), "kind": "low", "label": "✕", "anchor": "invalidated"},
                    ]
                    cycles.append(
                        {
                            "cycle_id": cycle_num,
                            "kind": "failed_w1",
                            "label": "Failed (I) Attempt",
                            "banner_label": f"C{cycle_num} · FAILED (I) {chg:+.0f}%",
                            "start_date": p0.date,
                            "end_date": p2.date,
                            "start_price": round(p0.price, 2),
                            "end_price": round(p2.price, 2),
                            "change_pct": round(chg, 1),
                            "rules_passed": 0,
                            "rules_total": 1,
                            "fib_summary": f"Rally to ${p1.price:.2f} broke origin ${p0.price:.2f}",
                            "status": "invalidated",
                            "macro_points": pts,
                            "subwaves": _extract_nested_subwaves(pts, sub_pivots),
                            "fib_zones": [],
                        }
                    )
                    i += 2
                    continue

            # Single macro leg up into boundary
            p1 = cleaned_hist[i + 1]
            chg = (p1.price / p0.price - 1.0) * 100.0
            cycle_num += 1
            pts = [
                {"time": p0.date, "price": round(p0.price, 4), "kind": "low", "label": "0", "anchor": "start"},
                {"time": p1.date, "price": round(p1.price, 4), "kind": "high", "label": "(I)", "anchor": "end"},
            ]
            cycles.append(
                {
                    "cycle_id": cycle_num,
                    "kind": "advance_1",
                    "label": "Macro Rally Leg (I)",
                    "banner_label": f"C{cycle_num} · RALLY {chg:+.0f}%",
                    "start_date": p0.date,
                    "end_date": p1.date,
                    "start_price": round(p0.price, 2),
                    "end_price": round(p1.price, 2),
                    "change_pct": round(chg, 1),
                    "rules_passed": 1,
                    "rules_total": 1,
                    "fib_summary": f"Single macro advance ${p0.price:.2f} → ${p1.price:.2f}",
                    "status": "completed",
                    "macro_points": pts,
                    "subwaves": _extract_nested_subwaves(pts, sub_pivots),
                    "fib_zones": [],
                }
            )
            i += 1
            continue

        # Case B: Macro Origin is HIGH -> Complex [W]-[X]-[Y] / [A]-[B]-[C] Correction / Decline Leg
        if i + 5 < n:
            pa, pb, pw, px, py = (
                cleaned_hist[i + 1],
                cleaned_hist[i + 2],
                cleaned_hist[i + 3],
                cleaned_hist[i + 4],
                cleaned_hist[i + 5],
            )
            if (
                pa.price < p0.price
                and pb.price > pa.price
                and pb.price < p0.price * 1.08
                and pw.price < pa.price
                and px.price > pw.price
                and px.price < pb.price
                and py.price <= pw.price * 1.03
            ):
                chg = (py.price / p0.price - 1.0) * 100.0
                cycle_num += 1
                pts = [
                    {"time": p0.date, "price": round(p0.price, 4), "kind": "high", "label": "0", "anchor": "start"},
                    {"time": pa.date, "price": round(pa.price, 4), "kind": "low", "label": "[A]"},
                    {"time": pb.date, "price": round(pb.price, 4), "kind": "high", "label": "[B]"},
                    {"time": pw.date, "price": round(pw.price, 4), "kind": "low", "label": "[W]"},
                    {"time": px.date, "price": round(px.price, 4), "kind": "high", "label": "[X]"},
                    {"time": py.date, "price": round(py.price, 4), "kind": "low", "label": "[Y]", "anchor": "end"},
                ]
                cycles.append(
                    {
                        "cycle_id": cycle_num,
                        "kind": "complex_wxy",
                        "label": "Macro Complex [W–X–Y]",
                        "banner_label": f"C{cycle_num} · [W–X–Y] {chg:+.0f}%",
                        "start_date": p0.date,
                        "end_date": py.date,
                        "start_price": round(p0.price, 2),
                        "end_price": round(py.price, 2),
                        "change_pct": round(chg, 1),
                        "rules_passed": 3,
                        "rules_total": 3,
                        "fib_summary": f"Double corrective decline to ${py.price:.2f}",
                        "status": "completed",
                        "macro_points": pts,
                        "subwaves": _extract_nested_subwaves(pts, sub_pivots),
                        "fib_zones": _build_cycle_fib_zones("complex_wxy", pts, p0.date, py.date, use_log),
                    }
                )
                i += 5
                continue

        if i + 3 < n:
            pa, pb, pc = cleaned_hist[i + 1], cleaned_hist[i + 2], cleaned_hist[i + 3]
            if pa.price < p0.price and pb.price > pa.price and pb.price < p0.price * 1.38 and pc.price < pb.price:
                b_ret = _retrace_ratio(p0.price, pa.price, pb.price, use_log)
                if b_ret > 1.05:
                    ctype = "Expanded Flat [A–B–C]" if pc.price < pa.price else "Running Flat [A–B–C]"
                elif b_ret >= 0.85:
                    ctype = "Regular Flat [A–B–C]"
                else:
                    ctype = "Zigzag [A–B–C]"
                chg = (pc.price / p0.price - 1.0) * 100.0
                cycle_num += 1
                pts = [
                    {"time": p0.date, "price": round(p0.price, 4), "kind": "high", "label": "0", "anchor": "start"},
                    {"time": pa.date, "price": round(pa.price, 4), "kind": "low", "label": "[A]"},
                    {"time": pb.date, "price": round(pb.price, 4), "kind": "high", "label": "[B]"},
                    {"time": pc.date, "price": round(pc.price, 4), "kind": "low", "label": "[C]", "anchor": "end"},
                ]
                cycles.append(
                    {
                        "cycle_id": cycle_num,
                        "kind": "correction_abc",
                        "label": f"Macro {ctype}",
                        "banner_label": f"C{cycle_num} · [A–B–C] {chg:+.0f}%",
                        "start_date": p0.date,
                        "end_date": pc.date,
                        "start_price": round(p0.price, 2),
                        "end_price": round(pc.price, 2),
                        "change_pct": round(chg, 1),
                        "rules_passed": 3,
                        "rules_total": 3,
                        "fib_summary": f"[B] retraced {b_ret*100:.0f}% of [A] → [C] @ ${pc.price:.2f}",
                        "status": "completed",
                        "macro_points": pts,
                        "subwaves": _extract_nested_subwaves(pts, sub_pivots),
                        "fib_zones": _build_cycle_fib_zones("correction_abc", pts, p0.date, pc.date, use_log),
                    }
                )
                i += 3
                continue

        # Single macro correction leg down into active origin
        pa = cleaned_hist[i + 1]
        chg = (pa.price / p0.price - 1.0) * 100.0
        cycle_num += 1
        pts = [
            {"time": p0.date, "price": round(p0.price, 4), "kind": "high", "label": "0", "anchor": "start"},
            {"time": pa.date, "price": round(pa.price, 4), "kind": "low", "label": "[A]", "anchor": "end"},
        ]
        cycles.append(
            {
                "cycle_id": cycle_num,
                "kind": "correction_1",
                "label": "Macro Decline Leg [A]",
                "banner_label": f"C{cycle_num} · DECLINE {chg:+.0f}%",
                "start_date": p0.date,
                "end_date": pa.date,
                "start_price": round(p0.price, 2),
                "end_price": round(pa.price, 2),
                "change_pct": round(chg, 1),
                "rules_passed": 1,
                "rules_total": 1,
                "fib_summary": f"Macro drawdown ${p0.price:.2f} → ${pa.price:.2f}",
                "status": "completed",
                "macro_points": pts,
                "subwaves": _extract_nested_subwaves(pts, sub_pivots),
                "fib_zones": [],
            }
        )
        i += 1

    # ----------------------------------------------------------------------
    # Active Right-Edge Cycle (Explicitly separates Macro spine + Subwaves!)
    # ----------------------------------------------------------------------
    if active_labeled_pivots:
        cycle_num += 1
        first_p = active_labeled_pivots[0][0]
        active_chg = ((last_close / first_p.price) - 1.0) * 100.0 if first_p.price > 0 else 0.0

        # If active count is 0 -> 1 -> A -> B -> 2(C), treat 0 -> (I) -> (II) as Macro and A-B-C as nested subwaves!
        labels_seq = [lbl for _, lbl in active_labeled_pivots]
        if labels_seq == ["0", "1", "A", "B", "2 (C)"]:
            p0, p1, pa, pb, p2 = [lp[0] for lp in active_labeled_pivots]
            active_macro_pts = [
                {"time": p0.date, "price": round(p0.price, 4), "kind": p0.kind, "label": "0", "anchor": "start"},
                {"time": p1.date, "price": round(p1.price, 4), "kind": p1.kind, "label": "(I)"},
                {"time": p2.date, "price": round(p2.price, 4), "kind": p2.kind, "label": "(II)"},
            ]
            # Nest internal subwaves inside (I), plus explicit a-b-c inside (II)
            sub_leg_1 = _extract_nested_subwaves(active_macro_pts[:2], sub_pivots)
            sub_leg_2 = [
                {
                    "parent_label": "(II)",
                    "is_motive": False,
                    "points": [
                        {"time": p1.date, "price": round(p1.price, 4), "kind": p1.kind, "label": "", "is_vertex": True},
                        {"time": pa.date, "price": round(pa.price, 4), "kind": pa.kind, "label": "a", "is_vertex": False},
                        {"time": pb.date, "price": round(pb.price, 4), "kind": pb.kind, "label": "b", "is_vertex": False},
                        {"time": p2.date, "price": round(p2.price, 4), "kind": p2.kind, "label": "c", "is_vertex": True},
                    ],
                }
            ]
            active_subwaves = sub_leg_1 + sub_leg_2
        else:
            active_macro_pts = []
            for idx_a, (piv, lbl) in enumerate(active_labeled_pivots):
                pt: dict[str, Any] = {
                    "time": piv.date,
                    "price": round(piv.price, 4),
                    "kind": piv.kind,
                    "label": _macro_label_for_active(lbl),
                }
                if idx_a == 0:
                    pt["anchor"] = "start"
                active_macro_pts.append(pt)
            active_subwaves = _extract_nested_subwaves(active_macro_pts, sub_pivots)

        # Add live right-edge developing extension tail if last bar moved beyond last pivot
        if active_macro_pts[-1]["time"] < last_bar_date:
            active_macro_pts.append(
                {
                    "time": last_bar_date,
                    "price": round(last_close, 4),
                    "kind": "high" if last_close >= active_macro_pts[-1]["price"] else "low",
                    "label": "NOW",
                    "anchor": "developing",
                }
            )

        badge = str(active_meta.get("badge", "Active"))
        cycles.append(
            {
                "cycle_id": cycle_num,
                "kind": str(active_meta.get("wave_phase", "active")),
                "label": f"Active · {badge}",
                "banner_label": f"ACTIVE · {badge.upper()}",
                "start_date": first_p.date,
                "end_date": last_bar_date,
                "start_price": round(first_p.price, 2),
                "end_price": round(last_close, 2),
                "change_pct": round(active_chg, 1),
                "rules_passed": int(active_meta.get("rules_passed", 0)),
                "rules_total": int(active_meta.get("rules_total", 3)),
                "fib_summary": str(active_meta.get("fib_summary", "")),
                "status": "active",
                "macro_points": active_macro_pts,
                "subwaves": active_subwaves,
                "fib_zones": list(active_meta.get("zones", [])),
            }
        )

    return {
        "cycles": cycles,  # Chronological order (oldest -> active) for canvas rendering
        "cycles_recent_first": list(reversed(cycles)),  # Recent first for Signal Inspector list
        "active_start_date": active_start_date,
    }
