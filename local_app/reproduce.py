"""Rebuild the original Round 1 report from verified inputs in an isolated directory."""

import hashlib
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REVISION = "ec8160ecf6cdb13f90b80cb2a1a33ecb846fead7"
ARCHIVES = {
    "PULSEWAVE_HISTORICAL_RAW.zip": "bd9b9058fb457edb364c81658da913a2f8cf09f22367d5b78726b196b08161f0",
    "PULSEWAVE_RESEARCH_METADATA.zip": "7441f60bd5336d78f0f5d686f167d89d11462d931b1dcb72c159d0a5501b7524",
}
REPORT = "backend/.cache/benchmark20y/_benchmark_report.json"


def prepare(source, target):
    raw, meta = [source / name for name in ARCHIVES]
    for path in (raw, meta):
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != ARCHIVES[path.name]:
                raise ValueError(f"Wrong reference archive: {path}")
    snapshot = HERE / "round1.tar.gz"
    if not snapshot.exists():
        snapshot = target / "round1.tar.gz"
        subprocess.run(
            ["git", "archive", "--format=tar.gz", f"--output={snapshot}", REVISION, "backend", "watchlist.json"],
            cwd=HERE.parent,
            check=True,
        )
    with tarfile.open(snapshot) as tar:
        tar.extractall(target, filter="data")
    with zipfile.ZipFile(raw) as archive:
        archive.extractall(target)
    with zipfile.ZipFile(meta) as archive:
        (target / "expected.json").write_bytes(archive.read(REPORT))
    lab = target / "backend/research/ew_benchmark_lab.py"
    code = lab.read_text().replace("os.cpu_count() or 2", "2")
    # Never bootstrap from external pickle files.
    lab.write_text(code.replace("if LEGACY_SCRATCH_TAPE.exists():", "if False:"))


def compare(target):
    reference = json.loads((target / "expected.json").read_bytes())
    actual = json.loads((target / REPORT).read_bytes())
    differences = []

    def visit(left, right, path):
        if isinstance(left, dict) and isinstance(right, dict):
            for key in sorted(left.keys() | right.keys()):
                visit(left.get(key, "<missing>"), right.get(key, "<missing>"), path + "/" + key)
        elif left != right:
            differences.append([path, left, right])

    visit(reference, actual, "")
    result = {"revision": REVISION, "matches": not differences, "differences": differences}
    (target / "comparison.json").write_text(json.dumps(result, indent=2))
    print(f"Report comparison: {len(differences)} differences. Results in {target}")
    return not differences


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1] == "--compare":
        run = Path(sys.argv[2]).resolve()
    else:
        run = Path(tempfile.mkdtemp(prefix="Round1-", dir=Path.cwd()))
        prepare(Path(sys.argv[1]).resolve(), run)
        subprocess.run(
            [sys.executable, "-u", "backend/research/ew_benchmark_lab.py"],
            cwd=run,
            env=dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1"),
            check=True,
        )
    sys.exit(0 if compare(run) else 1)
