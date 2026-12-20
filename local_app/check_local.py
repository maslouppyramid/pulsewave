"""Offline acceptance check for the assembled app folder."""

import json
import threading
import urllib.error
import urllib.request

from server import ThreadingHTTPServer, handler, library, watch_bars


def main():
    db, inventory = library()
    assert len(inventory["watch"]) == 74
    assert len(inventory["symbols"]) == 122
    for symbol in inventory["watch"]:
        rows = watch_bars(symbol)
        assert rows and all(None not in row for row in rows)
        assert [r[0] for r in rows] == sorted({r[0] for r in rows})
    locked = db.sql("SELECT ticker FROM prices WHERE cohort='holdout' LIMIT 1").fetchall()[0][0]
    with ThreadingHTTPServer(("127.0.0.1", 0), handler(db, inventory)) as http:
        threading.Thread(target=http.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{http.server_port}"
        try:
            for path in ["/api/bars/SPY", "/api/watch/SPY", "/api/library"]:
                with urllib.request.urlopen(url + path, timeout=15) as response:
                    assert json.load(response)
            for path in ["/api/bars/" + locked, "/api/watch/" + locked, "/PulseWave-211.parquet"]:
                try:
                    urllib.request.urlopen(url + path, timeout=15)
                except urllib.error.HTTPError as exc:
                    assert exc.code == 404
                else:
                    raise AssertionError(path)
        finally:
            http.shutdown()
    print("All local checks passed")


if __name__ == "__main__":
    main()
