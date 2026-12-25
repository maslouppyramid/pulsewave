"""Candle and price rules for Elliott map 2.0. Standard-library build, no feed or order dependencies."""

from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import pairwise
from math import isfinite, log
from statistics import median


@dataclass(frozen=True)
class Pivot:
    idx: int
    date: str
    price: float
    kind: str  # "low" or "high"


@dataclass(frozen=True)
class Turn:
    at: int  # first observable close, never the wick timestamp
    pivot: Pivot
    child: int  # offset into the immediately finer stream, -1 on the finest


@dataclass(frozen=True)
class Event:
    at: int
    point: Pivot
    action: str
    # A disconnected edge remains visible in history but supplies no child evidence.
    split: bool = False


@dataclass(frozen=True)
class Tape:
    dates: tuple
    high: list
    low: list
    close: list
    atr: list
    relative: list

    def clears(self, idx, kind, now, mode):
        high = kind == "high"
        price = (self.high if high else self.low)[idx]
        move = (price - self.close[now]) if high else (self.close[now] - price)
        floor = self.atr[idx - 1] * (1 if mode == "fine" else 2)
        if floor <= 0 or move < floor:
            return False
        if mode != "automatic" or self.relative[idx] is None:
            return True
        ratio = price / self.close[now] if high else self.close[now] / price
        return log(ratio) >= self.relative[idx]


class Path:
    """Chronological view of immutable events. Only the active tip can retire."""

    def __init__(self):
        self.turns = []
        self.index = {}
        self.splits = set()
        self.waiting = False
        self.last_at = -1

    def apply(self, event):
        p = event.point
        if event.at <= self.last_at or p.idx >= event.at:
            raise ValueError("Out-of-order or unconfirmed event")
        if event.action == "expire":
            if self.waiting or not self.turns or self.turns[-1].pivot != p:
                raise ValueError("Expiration outside active tip")
            self.last_at = event.at
            self.turns.pop()
            del self.index[p]
            self.splits.discard(p)
            self.waiting = True
            return
        if event.action not in ("confirm", "replace") or (event.action == "replace") != self.waiting:
            raise ValueError("Unexpected confirmation")
        if self.turns:
            last = self.turns[-1]
            if last.at >= event.at or last.pivot.idx >= p.idx or last.pivot.kind == p.kind:
                raise ValueError("Unordered confirmations")
        self.last_at = event.at
        self.waiting = False
        self.index[p] = len(self.turns)
        self.turns.append(Turn(event.at, p, -1))
        if event.split:
            self.splits.add(p)

    def between(self, a, b):
        if a not in self.index or b not in self.index:
            return ()
        points = tuple(t.pivot for t in self.turns[self.index[a] : self.index[b] + 1])
        return () if any(p in self.splits for p in points[1:]) else points


def history(events, through):
    state = Path()
    for e in events:
        if e.at > through:
            break
        state.apply(e)
    return state


def stream(data, mode, children=()):
    """Set reversal distance before each wick. Never use the wick as its own confirmation."""
    if mode not in ("fine", "fixed", "automatic"):
        raise ValueError("Unsupported degree")
    nested = mode != "fine"
    child = Path()
    live = Path()
    j = 0
    peak = bottom = 14
    want = None
    hi, lo = data.high, data.low
    for t in range(15, len(hi)):
        while j < len(children) and children[j].at <= t:
            child.apply(children[j])
            j += 1
        if hi[t] >= hi[peak]:
            peak = t
        if lo[t] <= lo[bottom]:
            bottom = t
        candidates = []
        for k, i, prices in (("low", bottom, lo), ("high", peak, hi)):
            if want is not None and want != k or i == t or not data.clears(i, k, t, mode):
                continue
            p = Pivot(i, data.dates[i], prices[i], k)
            if not nested or p in child.index:
                candidates.append(p)
        if len(candidates) == 1:
            p = candidates[0]
            split = bool(live.turns and not intact((live.turns[-1].pivot, p), hi, lo))
            e = Event(t, p, "replace" if live.waiting else "confirm", split)
            live.apply(e)
            yield e
            want = "low" if p.kind == "high" else "high"
            if want == "low":
                bottom = min(range(p.idx + 1, t + 1), key=lambda i: (lo[i], -i))
                peak = t
            else:
                peak = max(range(p.idx + 1, t + 1), key=lambda i: (hi[i], i))
                bottom = t
        elif live.turns and not live.waiting:
            p = live.turns[-1].pivot
            crossed = hi[t] > p.price if p.kind == "high" else lo[t] < p.price
            if crossed:
                e = Event(t, p, "expire")
                live.apply(e)
                yield e
                want = p.kind
                peak = bottom = t


def ranges(high, low, close):
    """Simple 14-bar true range mean. On bar i only value i-1 can set a new threshold."""
    tr = []
    sums = []
    for t, (h, l, c) in enumerate(zip(high, low, close, strict=True)):
        if not (0 < l <= c <= h and isfinite(h)):
            raise ValueError("Bad candle")
        tr.append(h - l if t == 0 else max(h, close[t - 1]) - min(l, close[t - 1]))
        sums.append(sum(tr[-14:]) / 14 if t >= 13 else None)
    return sums


def intact(points, high, low):
    """All parent interiors include both wicks of each intervening child pivot."""
    for p in points:
        if (
            p.kind not in ("low", "high")
            or not 0 <= p.idx < min(len(high), len(low))
            or not isfinite(p.price)
            or p.price <= 0
            or p.price != (high if p.kind == "high" else low)[p.idx]
        ):
            return False
    for a, b in pairwise(points):
        if a.idx >= b.idx or a.date >= b.date or a.kind == b.kind:
            return False
        lo, hi = (a.price, b.price) if a.kind == "low" else (b.price, a.price)
        if hi <= lo:
            return False
        if a.idx + 1 < b.idx and (min(low[a.idx + 1 : b.idx]) < lo or max(high[a.idx + 1 : b.idx]) > hi):
            return False
    return True


def forms(points, high, low):
    """Complete list of local price outlines. No hidden fallback for sparse data."""
    if not 3 <= len(points) <= 6 or not intact(points, high, low):
        return ()
    sign = 1 if points[0].kind == "low" else -1
    v = [sign * (p.price - points[0].price) for p in points]
    options = []
    if not impulse_issue(v):
        options.append("impulse")
    if len(v) in (3, 4) and (len(v) == 3 or v[3] > v[1]):
        if v[2] > 0:
            options.append("zigzag")
        if v[2] <= v[1] * 0.1:
            options.append("expanded_flat" if v[2] < 0 else "flat")
    if len(v) == 6:
        _, one, two, three, four, five = v
        if 0 < two < four < five < three < one:
            options.append("triangle")
        if (
            0 < two < four < one < three < five
            and one > three - two > five - four
            and one - two > three - four
            and (three - one) * (points[4].idx - points[2].idx) < (four - two) * (points[3].idx - points[1].idx)
        ):
            options.append("contracting_diagonal")
    return tuple(options)


def impulse_issue(v, diagonal=False):
    """Signed prices in the direction of the proposed impulse. Equal extremes do not extend a leg."""
    if v[2] <= v[0]:
        return "origin"
    if len(v) >= 4 and v[3] <= v[1]:
        return "third"
    if len(v) >= 5 and (v[4] <= v[2] or (not diagonal and v[4] <= v[1])):
        return "overlap"
    if len(v) == 6:
        if v[5] <= v[3]:
            return "fifth"
        if v[3] - v[2] < min(v[1] - v[0], v[5] - v[4]):
            return "shortest"
    return None


REASONS = {
    "inside": "A candle outside the proposed leg was skipped.",
    "origin": "Wave 2 touched or broke the Wave 1 origin.",
    "third": "Wave 3 did not pass the end of Wave 1.",
    "overlap": "Wave 4 entered Wave 1 territory.",
    "fifth": "Wave 5 did not pass the end of Wave 3.",
    "shortest": "Wave 3 is shorter in price than both Waves 1 and 5.",
}


def point(day, price, kind):
    return {"time": day, "price": round(float(price), 4), "kind": kind, "label": ""}


def _more_extreme(a, b):
    return a["price"] > b["price"] if a["kind"] == "high" else a["price"] < b["price"]


def _between(a, b, by_day):
    """Restore an opposite wick only on a distinct intervening candle."""
    if not by_day:
        return None
    opposite = "low" if a["kind"] == "high" else "high"
    extreme = min if opposite == "low" else max
    inner = (bar for day, bar in by_day.items() if a["time"] < day < b["time"])
    mid = extreme(inner, key=lambda r: r[opposite], default=None)
    if not mid:
        return None
    p = point(mid["time"], mid[opposite], opposite)
    if _more_extreme(p, a) and _more_extreme(p, b):
        return p
    return None


def path(start, end, turns, by_day=None):
    """Bound a finer series to two anchors without inventing intrabar order."""
    inner = {p["time"]: p for p in turns if start["time"] < p["time"] < end["time"]}
    chain = [start]
    for p in [*(inner[t] for t in sorted(inner)), end]:
        last = chain[-1]
        if p["kind"] != last["kind"]:
            chain.append(p)
            continue
        mid = _between(last, p, by_day)
        if mid:
            chain.extend([mid, p])
        elif last is not start:
            if p is end or _more_extreme(p, last):
                chain[-1] = p
        elif p is end:
            # Different anchors on adjacent candles can be of the same kind.
            # Draw a neutral boundary link, never a numbered wave.
            chain.append(end)
    return chain


def _labels(chain, motive):
    """Reserve impulse numbers for a five-leg count passing the hard price rules."""
    size = len(chain)
    if any(a["kind"] == b["kind"] or not _more_extreme(a, b) for a, b in pairwise(chain)):
        return []
    if size == 4 and not motive:
        return ["a", "b"]
    if size == 6 and motive:
        sign = 1 if chain[0]["kind"] == "low" else -1
        a, b, c, d, e, f = [sign * p["price"] for p in chain]
        if c > a and d > b and e > b and f > d and d - c >= min(b - a, f - e):
            return ["1", "2", "3", "4"]
    return []


def pattern(points):
    if len(points) == 6 and _labels(points, True):
        return "impulse"
    if len(points) == 4 and _labels(points, False):
        sign = 1 if points[0]["kind"] == "low" else -1
        a, b, c, d = (sign * p["price"] for p in points)
        if a < c < b < d:
            return "abc"
    return None


def _size(a, b):
    """Absolute log move, ordered without taking logs."""
    return max(a, b) / min(a, b)


def _failure(detail):
    return {"reason": detail}


def _degree(points, bars, start, end, motive):
    """Choose scale first. Never backtrack to alternative pivots to force a count."""
    n = 5 if motive else 3
    if end - start < n:
        return _failure("Too few turns for " + ("five waves" if motive else "a three-wave correction"))
    if (end - start) % 2 == 0:
        return _failure("Both boundaries are on the same side")
    path = list(range(start, end + 1))
    prices = [p["price"] for p in points]
    removed = 1.0
    while len(path) > n + 1:
        # Reduce one small excursion at a time, preserving both actual anchors.
        # This also permits a smaller rally inside a large pullback.
        moves = [(_size(prices[path[i]], prices[path[i + 1]]), i) for i in range(1, len(path) - 2)]
        size, index = min(moves)
        removed = max(removed, size)
        del path[index : index + 2]
    if any(_size(prices[i], prices[j]) <= removed for i, j in pairwise(path)):
        return _failure("A smaller degree cannot be separated from the main turns")
    for i, j in pairwise(path):
        low, high = sorted((prices[i], prices[j]))
        if any(not low <= prices[k] <= high for k in range(i + 1, j)):
            return _failure("An interior turn exceeds its proposed wave")
        if any(
            b["low"] < low - 0.000051 or b["high"] > high + 0.000051
            for b in bars
            if points[i]["time"] < b["time"] < points[j]["time"]
        ):
            return _failure("An intervening candle exceeds its proposed wave")
    selected = [points[i] for i in path]
    sign = 1 if selected[0]["kind"] == "low" else -1
    values = [sign * p["price"] for p in selected]
    if motive:
        a, b, c, d, e, f = values
        if c <= a:
            return _failure("Wave 2 breaks the origin")
        if d <= b:
            return _failure("Wave 3 fails to pass wave 1")
        if e <= b:
            return _failure(f"Wave 4 at ${abs(e):.2f} overlaps wave 1 ending at ${abs(b):.2f}")
        if f <= d:
            return _failure("Wave 5 fails to pass wave 3")
        if d - c < min(b - a, f - e):
            return _failure("Wave 3 is the shortest advancing wave")
    else:
        a, b, c, d = values
        if not a < c < b < d:
            return _failure("A simple ABC needs B inside A and C beyond A")
    if pattern(selected) != ("impulse" if motive else "abc"):
        return _failure("Turn direction conflicts with the parent")
    return {"kind": "impulse" if motive else "abc", "indices": path}


@dataclass(frozen=True)
class Boundary:
    issue: str | None
    days: tuple[int, ...] = ()


def friday(day):
    d = date.fromisoformat(day)
    return (d + timedelta(days=4 - d.weekday())).isoformat()


class Sessions:
    def __init__(self, daily):
        self.high = [row["high"] for row in daily]
        self.low = [row["low"] for row in daily]
        self.dates = tuple(row["time"] for row in daily)
        if any(a >= b for a, b in pairwise(self.dates)):
            raise ValueError("Expected ordered session dates")
        self.weeks = defaultdict(list)
        for j, day in enumerate(self.dates):
            self.weeks[friday(day)].append(j)

    def check(self, points, asof):
        """Call after calendar continuity checks, with an already closed Weekly candle."""
        end = bisect_right(self.dates, asof)
        days = []
        for p in points:
            if p.date > asof or p.kind not in ("low", "high"):
                raise ValueError("Invalid or future wick")
            values = self.high if p.kind == "high" else self.low
            observed = [j for j in self.weeks.get(friday(p.date), ()) if j < end]
            if not observed or (max if p.kind == "high" else min)(values[j] for j in observed) != p.price:
                return Boundary("missing_wick")
            hits = [j for j in observed if values[j] == p.price]
            if len(hits) != 1:
                return Boundary("tied_wick")
            days.append(hits[0])
        for (i, j), (a, b) in zip(pairwise(days), pairwise(points), strict=True):
            if i >= j or a.kind == b.kind:
                return Boundary("broken_span", tuple(days))
            lo, hi = sorted([a.price, b.price])
            if any(self.low[k] < lo or self.high[k] > hi for k in range(i + 1, j)):
                return Boundary("broken_span", tuple(days))
        return Boundary(None, tuple(days))


def tape(rows, timeframe):
    dates = tuple(r["time"] for r in rows)
    if not dates or any(a >= b for a, b in pairwise(dates)):
        raise ValueError("Expected ordered candles")
    high, low, close = ([r[k] for r in rows] for k in ("high", "low", "close"))
    atr = ranges(high, low, close)
    # Logarithmic scale is needed only by the outer weekly degree.
    relative = [None] * len(rows)
    if timeframe == "weekly":
        spans = []
        for i in range(9, len(dates)):
            if len(spans) >= 14:
                relative[i] = median(spans[-104:])
            spans.append(log(max(high[i - 9 : i + 1]) / min(low[i - 9 : i + 1])))
    return Tape(dates, high, low, close, atr, relative)
