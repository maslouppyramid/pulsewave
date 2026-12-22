"""Offline summary. Private replay is opt-in and excluded from the portable library."""

import argparse
import json
from pathlib import Path

REG = Path(__file__).parent / "registry/relative_strength"


def playback():
    from .breakout_watch import data

    rows = []
    for key, t, c, m in data():
        if key != "main":
            continue
        for r in t.itertuples():
            i = c.index.get_loc(r.date)
            p = c[r.stock].iloc[i - 63 : i + 22].to_numpy()
            path = 100 * (p[43:] / p[:63].max() - 1)
            rows.append(
                [
                    r.date,
                    r.stock,
                    m[r.stock],
                    round(r.units, 6),
                    bool(r.volume),
                    bool(r.industry),
                    bool(r.false5),
                    bool(r.held),
                    round(r.gap * 100, 6),
                    path.round(5).tolist(),
                ]
            )
    return rows[::-1]


def render(file, private):
    sections = [
        json.loads((REG / ("RS-" + name + ".json")).read_bytes())
        for name in ("07-09.result", "07-09.review", "10.result")
    ]
    text = Path(__file__).with_suffix(".html").read_text()
    file.write_text(
        text.replace("__DATA__", json.dumps([*sections, playback() if private else []], separators=(",", ":")))
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    parser.add_argument("--private", action="store_true")
    args = parser.parse_args()
    render(args.file, args.private)
