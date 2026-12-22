"""Render RS-06 offline from the aggregate registry alone."""

import argparse
import json
from pathlib import Path


def render(destination):
    folder = Path(__file__).parent / "registry/relative_strength"

    def read(part):
        return json.loads((folder / f"RS-06.{part}.json").read_text())

    data = [read("result")["rules"], read("review")["post_score_breakout_21"], read("plan")["groups"]]
    template = Path(__file__).with_suffix(".html").read_text()
    destination.write_text(template.replace("__PAYLOAD__", json.dumps(data, separators=(",", ":"))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    render(parser.parse_args().destination)
