"""Elliott map 2.0. One as-of weekly count, projected onto the actual daily sessions.

The mapper has no target, signal, position, future return or ticker input. Every
candidate is selected before any chart or forecast adapter can see it.
"""

from dataclasses import replace
from datetime import date, timedelta
from itertools import pairwise

from .pkg1_map_core import (
    REASONS,
    Pivot,
    Sessions,
    _degree,
    forms,
    friday,
    history,
    impulse_issue,
    intact,
    path,
    stream,
    tape,
)

VERSION = "2.0"
SCALES = {"tight": 0.7, "medium": 1.0, "wide": 2.0}
PATTERNS = {
    "zigzag": ("ABC", "535"),
    "flat": ("ABC", "335"),
    "expanded_flat": ("ABC", "335"),
    "impulse": ("12345", "53535"),
    "contracting_diagonal": ("12345", "33333"),
    "triangle": ("ABCDE", "33333"),
}


def _scaled(data, scale):
    return replace(data, atr=[None if value is None else scale * value for value in data.atr])


def _pivot(p, **attrs):
    return dict(time=p.date, price=p.price, kind=p.kind, label="", **attrs)


def _breaks(dates, expected, weekly=False):
    if weekly:
        # A sparse listing can reach further back than the 260-bar
        # benchmark window. Consecutive weekly buckets must still be adjacent.
        buckets = [date.fromisoformat(friday(d)) for d in dates]
        return {i for i in range(1, len(buckets)) if buckets[i] - buckets[i - 1] != timedelta(days=7)}
    position = {k: i for i, k in enumerate(expected)}
    return {
        i
        for i in range(1, len(dates))
        if dates[i] not in position or position.get(dates[i - 1]) != position[dates[i]] - 1
    }


def _groups(points, fixed, broad):
    """Partition at nested weekly extremes, before considering shape.

    Keep the preceding broad turn where possible. In a long broad move
    anchor at a contained, intermediate turn. Do not search for an easier
    start when the selected span fails. Unpartitioned swings stay visible.
    """
    end = len(points) - 1
    groups = []
    while end > 0:
        start = next((i for i in range(end - 1, -1, -1) if points[i] in broad), 0)
        if end - start > 5:
            choices = [i for i in range(start + 1, end) if points[i] in fixed]
            if choices:
                start = next((i for i in choices if end - i <= 5), choices[-1])
        groups.append((start, end))
        end = start
    return groups[::-1]


def _split_overlap(pts, w, diagonal):
    """Retain the original 0–3 if a subsequent fourth turn rules out a standard impulse.

    No moving the origin to find a fit. A valid whole-span alternative (e.g.
    a diagonal) takes precedence. Check both resulting paths separately.
    """
    if len(pts) not in (5, 6) or classify(pts, w, diagonal)[0]:
        return False
    first = pts[:4]
    if "impulse" not in classify(first, w, diagonal)[0]:
        return False
    return bool(classify(first, w, diagonal, [pts[4].price])[0]) and (
        pts[4].price >= pts[1].price if pts[1].kind == "low" else pts[4].price <= pts[1].price
    )


def classify(points, w, diagonal=False, after=()):
    """Resolve competing *standard* counts using only subsequent observed prices."""
    n = len(points) - 1
    if n < 2:
        return [], "One leg cannot distinguish a correction from an impulse."
    if n > 5:
        return [], "More than five turns at this degree. No simple count covers the whole move."
    if not intact(points, w.high, w.low):
        return [], REASONS["inside"]
    names = [k for k in forms(points, w.high, w.low) if diagonal or k != "contracting_diagonal"]
    sign = 1 if points[0].kind == "low" else -1
    prices = [p.price * sign for p in points]
    why = ""
    # A strict Wave 4 cannot enter Wave 1 territory. Stop at the next
    # confirmed turn, excluding an unordered same-session wick.
    if n == 3 and "impulse" in names and any(sign * price <= prices[1] for price in after):
        names.remove("impulse")
        why = f"Price reached Wave 1 territory at ${points[1].price:.2f}. A standard Wave 4 no longer fits."
    if not names and not why:
        why = REASONS.get(impulse_issue(prices), "No simple count fits these boundaries.")
    if not names:
        why = why.replace("Wave 3 has yet to clear the Wave 1 high.", "Wave 3 did not pass the end of Wave 1.").replace(
            "Wave 5 has yet to clear the Wave 3 high. Truncation is unverified.",
            "Wave 5 did not pass the end of Wave 3.",
        )
    return names, why


def _labels(names, n):
    return ["/".join(dict.fromkeys(PATTERNS[name][0][i] for name in names)) for i in range(n)]


def _description(names, n):
    words = []
    for name in names:
        if name == "impulse":
            words.append("1–5 impulse" if n == 5 else "–".join("1234"[:n]))
        elif name == "zigzag":
            words.append("A–B–C" if n == 3 else "A–B")
        else:
            words.append(name.replace("_", " ").capitalize())
    return " or ".join(words) or "Unresolved"


def _child(a, b, turns, bars, role, parent):
    """A child must consume both exact dated boundaries and the full interior."""
    chain = path(_pivot(a), _pivot(b), turns)
    motive = role == "5"
    for i, p in enumerate(chain):
        p["is_vertex"] = i == 0 or i == len(chain) - 1
    if not role:
        result = {"reason": "The parent has no unique subdivision rule."}
    elif any(
        x["kind"] == y["kind"] or (x["price"] >= y["price"] if x["kind"] == "low" else x["price"] <= y["price"])
        for x, y in pairwise(chain)
    ):
        result = {"reason": "The finer turns do not alternate in price and time."}
    else:
        result = _degree(chain, bars, 0, len(chain) - 1, motive)
    indices = result.get("indices", [])
    for j, label in zip(indices[1:-1], "12345" if motive else "abc"):
        chain[j]["label"] = label
    return {"points": chain, "is_motive": motive, "parent_label": parent, "subdivision": result}


class Mapper:
    def __init__(self, weekly, daily, reference=None):
        # Use the benchmark session lists from this exact release, including holiday weeks.
        if reference is None:
            reference = {"weekly": [r["time"] for r in weekly], "daily": [r["time"] for r in daily]}
        self.w = tape(weekly, "weekly")
        self.asof = self.w.dates[-1]
        self.week_gaps = _breaks(self.w.dates, reference["weekly"], True)
        self.daily = [b for b in daily if b["time"] <= self.asof]
        self.sessions = Sessions(self.daily) if self.daily else None
        self.days = tape(self.daily, "daily") if self.daily else None
        self.day_gaps = _breaks(self.days.dates, reference["daily"]) if self.days else set()
        self.complete = set()
        if self.sessions:
            first = date.fromisoformat(self.days.dates[0])
            monday = first - timedelta(days=first.weekday())
            expected = {}
            for d in reference["daily"]:
                if d < monday.isoformat() or d > friday(self.asof):
                    continue
                expected.setdefault(friday(d), []).append(d)
            for i, bar in enumerate(weekly):
                group = friday(bar["time"])
                rows = [self.daily[j] for j in self.sessions.weeks.get(group, ())]
                if (
                    rows
                    and [r["time"] for r in rows] == expected.get(group)
                    and max(r["high"] for r in rows) == bar["high"]
                    and min(r["low"] for r in rows) == bar["low"]
                    and rows[-1]["close"] == bar["close"]
                ):
                    self.complete.add(i)

    def boundary(self, points):
        if not self.sessions or friday(points[0].date) < friday(self.days.dates[0]):
            return [], "Outside daily history", False
        check = self.sessions.check(points, self.asof)
        if check.issue:
            return (
                [],
                {
                    "tied_wick": "Two sessions share a weekly extreme",
                    "broken_span": "A daily wick crosses a weekly leg",
                    "missing_wick": "Missing daily extreme",
                }[check.issue],
                True,
            )
        if any(i not in self.complete for i in range(points[0].idx, points[-1].idx + 1)):
            return [], "Missing or inconsistent daily candles", True
        if any(check.days[0] < gap <= check.days[-1] for gap in self.day_gaps):
            return [], "Missing trading session", True
        return (
            [Pivot(i, self.days.dates[i], p.price, p.kind) for i, p in zip(check.days, points, strict=True)],
            "",
            False,
        )

    def map(self, sensitivity, diagonal=False):
        scale = SCALES[sensitivity]
        w = _scaled(self.w, scale)
        end = len(w.dates) - 1
        events = list(stream(w, "fine"))
        selected = history(events, end)
        fixed = history(stream(w, "fixed", events), end)
        broad = history(stream(w, "automatic", events), end)
        points = [t.pivot for t in selected.turns]
        groups = []
        overlap = set()
        for a, b in _groups(points, fixed.index, broad.index):
            if _split_overlap(points[a : b + 1], w, diagonal):
                groups.append((a, a + 3))
                overlap.add(a + 3)
                a += 3
            groups.append((a, b))
        turns = []
        if self.days:
            chain = history(stream(_scaled(self.days, scale), "fine"), len(self.daily) - 1)
            turns = [_pivot(t.pivot) for t in chain.turns]
        weekly, daily = [], []
        result = {
            "version": VERSION,
            "asof": self.asof,
            "status": "unresolved",
            "label": "Unresolved",
            "reason": "Waiting for confirmed weekly turns.",
            "anchors": [],
            "forms": [],
            "matched": 0,
            "legs": 0,
        }
        for number, (i, j) in enumerate(groups, 1):
            active = j == len(points) - 1
            pts = points[i : j + 1]
            ds, alignment, blocked = self.boundary(pts)
            # Check from the actual final session if available. Otherwise use
            # only later weekly bars, never the other wick of the pivot bar.
            counter = "high" if pts[-1].kind == "low" else "low"
            until = end if active else points[j + 1].idx
            after = getattr(w, counter)[pts[-1].idx + 1 : until + 1]
            if ds:
                after = [
                    d[counter] for d in self.daily[ds[-1].idx + 1 :] if friday(d["time"]) <= friday(w.dates[until])
                ]
            names, reason = classify(pts, w, diagonal, after)
            if selected.waiting and active:
                names, reason = [], "The last weekly extreme broke. Waiting for a replacement."
            elif any(pts[0].idx < gap <= (end if active else pts[-1].idx) for gap in self.week_gaps):
                names, reason = [], "Missing weekly candle."
            elif blocked:
                names, reason = [], alignment + "."
            elif i in overlap:
                reason = "Earlier Wave 4 overlapped Wave 1. " + (reason or "A new path starts at the third turn.")
            n = j - i
            labels = _labels(names, n)
            title = _description(names, n)
            roles = [{PATTERNS[k][1][m] for k in names} for m in range(n)]
            children = [
                _child(
                    a,
                    b,
                    turns,
                    self.daily[a.idx : b.idx + 1],
                    next(iter(roles[m])) if len(roles[m]) == 1 else None,
                    labels[m],
                )
                for m, (a, b) in enumerate(pairwise(ds))
            ]
            anchors = []
            for m, p in enumerate(pts):
                anchor = _pivot(p, confirmed=w.dates[selected.turns[i + m].at])
                anchor.update(label=labels[m - 1] if m else "0", session=ds[m].date if ds else None)
                if m:
                    anchor["child"] = children[m - 1]["subdivision"] if ds else {"reason": alignment}
                anchors.append(anchor)
            matched = sum("indices" in c["subdivision"] for c in children)
            status = (
                "unresolved"
                if not names
                else "competing"
                if len(names) > 1
                else "subdivided"
                if matched == n
                else "candidate"
            )
            direction = "up" if pts[0].kind == "low" else "down"
            if active:
                result.update(
                    label=title,
                    forms=names,
                    reason=reason,
                    status=status,
                    direction=direction,
                    anchors=anchors,
                    legs=n,
                    matched=matched,
                    alignment=alignment,
                )
            # Weekly bars may hide several daily turns. Only draw a smaller
            # path on Weekly if each point survives aggregation as its own wick.
            weeks = {friday(t): k for k, t in enumerate(w.dates)}
            compact = []
            for child in children:
                if "indices" not in child["subdivision"]:
                    continue
                projected = []
                for p in child["points"]:
                    week = weeks[friday(p["time"])]
                    if (projected and w.dates[week] <= projected[-1]["time"]) or getattr(w, p["kind"])[week] != p[
                        "price"
                    ]:
                        break
                    projected.append({**p, "time": w.dates[week]})
                else:
                    compact.append({**child, "points": projected})
            for dest, pivots, sub in [(weekly, pts, compact), (daily, ds, children)]:
                if not pivots:
                    continue
                macro = [_pivot(p) for p in pivots]
                macro[0].update(label="0", anchor="start")
                for idx, label in enumerate(labels, 1):
                    macro[idx]["label"] = label
                macro[-1]["anchor"] = "end"
                if active:
                    data = self.daily if dest is daily else None
                    when = data[-1]["time"] if data else self.asof
                    close = data[-1]["close"] if data else w.close[-1]
                    if when > macro[-1]["time"]:
                        macro.append(
                            {"time": when, "price": close, "kind": counter, "label": "", "anchor": "developing"}
                        )
                shared = dest[-1]["macro_points"][-1] if dest and dest[-1]["end_date"] == pivots[0].date else None
                dest.append(
                    {
                        "shared_label": shared["label"] if shared else "",
                        "cycle_id": number,
                        "kind": "map" if names else "unresolved",
                        "status": "active" if active else "completed",
                        "label": title,
                        "banner_label": f"{'W' if active else 'W' + str(number)} · {title}",
                        "start_date": pivots[0].date,
                        "end_date": macro[-1]["time"],
                        "start_price": pts[0].price,
                        "end_price": pts[-1].price,
                        "change_pct": round((pts[-1].price / pts[0].price - 1) * 100, 1),
                        "rules_passed": 0,
                        "rules_total": 0,
                        "fib_summary": reason or title,
                        "macro_points": macro,
                        "subwaves": sub,
                    }
                )
        return result, weekly, daily


def daily_move(reading, data, gaps, scale, diagonal):
    """Count the unfinished leg from the exact parent wick. Never vote on the weekly close."""
    origin = reading["anchors"][-1] if reading["anchors"] else None
    if not origin or not origin.get("session"):
        return None
    first = data.dates.index(origin["session"])
    if any(first < gap for gap in gaps):
        return None
    d = _scaled(data, scale)
    anchor = Pivot(first, origin["session"], origin["price"], origin["kind"])
    live = history(stream(d, "fine"), len(d.dates) - 1)
    pivots = [anchor, *(t.pivot for t in live.turns if t.pivot.idx > first)]
    last = pivots[-1]
    counter = d.high if last.kind == "low" else d.low
    after = counter[last.idx + 1 :]
    names, why = classify(pivots, d, diagonal, after)
    if live.waiting or not intact(pivots, d.high, d.low):
        names, why = [], "Waiting for an intact daily sequence."
    if (anchor.kind == "high" and max(d.high[first:]) > anchor.price) or (
        anchor.kind == "low" and min(d.low[first:]) < anchor.price
    ):
        names, why = [], "The weekly pivot has been crossed. Recheck at the next weekly close."
    points = []
    for p, label in zip(pivots[1:], _labels(names, len(pivots) - 1), strict=True):
        point = _pivot(p, anchor="developing")
        point["label"] = "d" + label.lower() if label else ""
        points.append(point)
    points.append(
        {
            "time": d.dates[-1],
            "kind": "high" if last.kind == "low" else "low",
            "price": d.close[-1],
            "label": "",
            "anchor": "developing",
        }
    )
    return {"label": _description(names, len(pivots) - 1), "reason": why, "points": points}


def attach_counts(index, payloads, package):
    """Bind one reading to each pair of variants and the lightweight index."""
    reference = {
        tf: [bar["time"] for bar in payloads["SPY"]["timeframes"][tf]["candles"]] for tf in ("daily", "weekly")
    }
    for row in index["tickers"]:
        frames = payloads[row["ticker"]]["timeframes"]
        if not all(tf in frames and tf in row["timeframes"] for tf in ("weekly", "daily")):
            continue
        w, d = frames["weekly"], frames["daily"]
        if not w["candles"] or not d["candles"]:
            continue
        weekly = w["packages"][package].get("variants") or {}
        daily = d["packages"][package].get("variants") or {}
        if "medium_strict" not in weekly or "medium_strict" not in daily:
            continue
        mapper = Mapper(w["candles"], d["candles"], reference)
        live_days = tape(d["candles"], "daily")
        gaps = _breaks(live_days.dates, reference["daily"])
        for key in weekly.keys() & daily.keys():
            sensitivity, option = key.split("_")
            reading, wc, dc = mapper.map(sensitivity, option == "diag")
            for tf, source, cycles in (("weekly", weekly, wc), ("daily", daily, dc)):
                source[key]["wave_map"] = dict(**reading, cycles=cycles)
                if tf == "daily":
                    source[key]["wave_map"]["daily_move"] = daily_move(
                        reading, live_days, gaps, SCALES[sensitivity], option == "diag"
                    )
                if key == "medium_strict":
                    row["timeframes"][tf]["wave_count"] = reading
    index["elliott_map_version"] = VERSION
