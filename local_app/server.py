"""Local PulseWave research library. No broker, remote services or write endpoints."""

import hashlib
import json
import sys
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import duckdb

HERE = Path(__file__).resolve().parent
DATA = HERE / "PulseWave-211.parquet"
SHA = "d50b9418cdea52163333dd70a5f3d34c0cb5fc760adbc819773be5f601e61001"


def library():
    with DATA.open("rb") as source:
        checksum = hashlib.file_digest(source, "sha256").hexdigest()
    if checksum != SHA:
        raise ValueError("Invalid dataset. Restore PulseWave-211.parquet from your backup.")
    db = duckdb.connect(config={"threads": 2, "memory_limit": "512MB"})
    db.read_parquet(str(DATA)).create_view("prices")
    stats = db.sql("""
        SELECT cohort, count(distinct ticker), count(*), min(date), max(date)
        FROM prices GROUP BY cohort ORDER BY cohort
    """).fetchall()
    if {k: n for k, n, *_ in stats} != {"development": 90, "discovery": 32, "holdout": 89}:
        raise ValueError("Unexpected cohort sizes")
    symbols = dict(
        db.sql("""
        SELECT DISTINCT ticker, cohort FROM prices WHERE cohort != 'holdout' ORDER BY ticker
    """).fetchall()
    )
    cache = HERE / "PULSEWAVE_WATCHLIST_CACHE.zip"
    with cache.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != (
            "885b00f157158b41fb87b788dbbd251eb7eccb7a4dd191b405535d309e7deee4"
        ):
            raise ValueError("Watchlist snapshot mismatch")
    groups = json.loads((HERE / "watchlist.json").read_text())["groups"]
    watch = {t: g["name"] for g in groups for t in g["tickers"]}
    blocked = {t for (t,) in db.sql("SELECT DISTINCT ticker FROM prices WHERE cohort='holdout'").fetchall()}
    if blocked.intersection(watch):
        raise ValueError("Holdout overlap")
    return db, {"groups": stats, "symbols": symbols, "watch": watch}


def watch_bars(symbol):
    with zipfile.ZipFile(HERE / "PULSEWAVE_WATCHLIST_CACHE.zip") as z:
        raw = json.loads(z.read(f"backend/.cache/{symbol}_2026-12-14.json"))
    return [[r["date"][:10], r["adjOpen"], r["adjHigh"], r["adjLow"], r["adjClose"], r["adjVolume"]] for r in raw]


def handler(db, inventory):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            port = self.server.server_port
            if self.headers.get("Host") != f"127.0.0.1:{port}":
                return self.send_error(403)
            path = urlsplit(self.path).path
            if path == "/":
                body, mime = (HERE / "index.html").read_bytes(), "text/html; charset=utf-8"
            elif path == "/charts.js":
                body, mime = (HERE / "charts.js").read_bytes(), "application/javascript"
            elif path == "/api/library":
                body, mime = json.dumps(inventory, default=str).encode(), "application/json"
            elif path.startswith("/api/watch/") and path[11:] in inventory["watch"]:
                body = json.dumps(watch_bars(path[11:]), allow_nan=False).encode()
                mime = "application/json"
            elif path.startswith("/api/bars/") and path[10:] in inventory["symbols"]:
                rows = (
                    db.cursor()
                    .execute(
                        """
                    SELECT date, adjOpen, adjHigh, adjLow, adjClose, adjVolume
                    FROM prices WHERE ticker = ? AND cohort != 'holdout' ORDER BY date
                """,
                        [path[10:]],
                    )
                    .fetchall()
                )
                body = json.dumps(rows, default=str, allow_nan=False).encode()
                mime = "application/json"
            else:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'self' 'unsafe-inline'; "
                "style-src 'unsafe-inline'; frame-ancestors 'none'; img-src data: 'self'",
            )
            self.end_headers()
            self.wfile.write(body)

    return Handler


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 0), handler(*library())) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"PulseWave local  {url}   Press Control+C to stop.", flush=True)
        if "--no-browser" not in sys.argv:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
