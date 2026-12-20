"""Verify a private PulseWave export offline. Never deserialize archived code or tapes."""

import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORIGINAL_SHA256 = "78107f1fd0d311c7d66c99304b127dc0d86c7b1be849dc20401a7bd21a17e57d"


def verify(archive: Path, output: Path, digest: str = ORIGINAL_SHA256) -> None:
    with archive.open("rb") as source:
        checksum = hashlib.file_digest(source, "sha256").hexdigest()
    if checksum != digest:
        raise ValueError("Archive checksum differs from trusted export")
    splits = json.loads((ROOT / "benchmark_universe.json").read_text())["splits"]
    with zipfile.ZipFile(archive) as backup:
        if backup.testzip():
            raise ValueError("Backup CRC failure")
        checks = backup.read("PulseWave-SHA256.txt").decode().splitlines()
        for line in checks:
            expected, name = line.split()
            if hashlib.sha256(backup.read(name)).hexdigest() != expected:
                raise ValueError(f"Invalid checksum for {name}")
        inventory = list(csv.DictReader(io.StringIO(backup.read("PulseWave-211.csv").decode())))
        raw = io.BytesIO(backup.read("PULSEWAVE_HISTORICAL_RAW.zip"))
    if len({r["ticker"] for r in inventory}) != 211 or len(inventory) != 211:
        raise ValueError("Expected 211 distinct instruments")
    for group, key in [("development", "dev"), ("holdout", "holdout")]:
        if {r["ticker"] for r in inventory if r["cohort"] == group} != set(splits[key]):
            raise ValueError(f"Unexpected membership in {group}")
    output.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(raw) as data:
        if len(data.namelist()) != len(inventory):
            raise ValueError("Unexpected raw series count")
        for item in inventory:
            symbol = item["ticker"]
            if not re.fullmatch(r"[A-Z0-9.-]+", symbol):
                raise ValueError("Invalid instrument")
            folder = "hist20y" if item["cohort"] == "discovery" else "benchmark20y"
            filename = f"{folder}/{symbol}.json"
            blob = data.read("backend/.cache/" + filename)
            target = output / filename
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(blob)
            restored = target.read_bytes()
            dates = [row["date"][:10] for row in json.loads(restored)]
            if (
                hashlib.sha256(restored).hexdigest() != item["sha256"]
                or len(dates) != int(item["bars"])
                or dates != sorted(set(dates))
                or dates[0] != item["first_day"]
                or dates[-1] != item["last_day"]
            ):
                raise ValueError(f"Restore failed for {symbol}")
    print("Verified", Counter(row["cohort"] for row in inventory))


BASELINE = "ec8160ecf6cdb13f90b80cb2a1a33ecb846fead7"


def replay(folder: Path) -> None:
    """Run the registered historical engine in isolation. Later engines changed the weekly filters."""
    from backend.research.registry import load_experiments

    project = folder.parent / "baseline"
    project.mkdir()

    # Load only tracked Python source at the original immutable revision.
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT.parents[1])

    names = git("ls-tree", "-r", "--name-only", BASELINE, "--", ":(top)backend").decode().splitlines()
    for name in names:
        if name.endswith(".py"):
            target = project / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(git("show", f"{BASELINE}:{name}"))
    # Make only discovery symbols visible to this process.
    (project / "backend/.cache").mkdir()
    (folder / "hist20y").rename(project / "backend/.cache/hist20y")
    runner = project / "replay.py"
    runner.write_text("""
from pathlib import Path
import json
from unittest.mock import patch
from backend.research import ew_benchmark_lab as lab
lab.LEGACY_SCRATCH_TAPE = Path("disabled")
items = [(p.stem, "SetA", "Discovery", p) for p in sorted(lab.HIST20Y_DIR.glob("*.json"))]
with patch("os.cpu_count", return_value=2):
    tapes, _ = lab._ensure_all_tapes(items)
result = {tf: lab._run_experiment(tapes, tf, {"mode": "pullback"})["all"] for tf in ("daily", "weekly")}
Path("results.json").write_text(json.dumps(result))
""")
    subprocess.run([sys.executable, "-u", runner.name], cwd=project, check=True)
    actual = json.loads((project / "results.json").read_text())
    expected = {r["timeframe"]: r["set_a"] for r in load_experiments() if r["exp_id"] == "R1_E0_Baseline"}
    if actual != expected:
        raise ValueError(f"Discovery replay mismatch: {actual}")
    print("Discovery baseline matched", BASELINE, actual)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--replay-discovery", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp) / "restore"
        verify(args.archive, directory)
        if args.replay_discovery:
            replay(directory)
