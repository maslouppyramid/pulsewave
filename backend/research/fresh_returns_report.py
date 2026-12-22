"""Render the private interactive RS-05 report from the verified monthly portfolio ledger."""

import argparse
import csv
import json
from pathlib import Path

from . import fresh_returns as study


def render(destination):
    doc = json.loads(study.RESULT.read_text())
    ledger = study.AUDIT / "monthly.csv"
    study.require(study.rs.digest(ledger) == doc["audits"]["monthly"], "Monthly records changed")
    panels = doc["panels"]
    series = {name: {h: [] for h in s["horizons"]} for name, s in panels.items()}
    with ledger.open() as f:
        for row in csv.DictReader(f):
            series[row["panel"]][row["h"]].append([row["date"], float(row["Fresh"]), float(row["Passive"])])
    html = Path(__file__).with_suffix(".html").read_text()
    destination.write_text(html.replace("__PAYLOAD__", json.dumps([panels, series], separators=(",", ":"))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    render(parser.parse_args().destination)
