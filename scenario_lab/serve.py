"""Cloud scenario viewer using only archived, unlocked series."""
import gzip
import json
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CACHE = ROOT / 'backend/.cache'
splits = json.loads((ROOT / 'backend/research/benchmark_universe.json').read_text())['splits']
watch = json.loads((ROOT / 'watchlist.json').read_text())['groups']
sources = {
    'Discovery': {p.stem: p for p in sorted((CACHE / 'hist20y').glob('[A-Z]*.json'))},
    'Development': {s: CACHE / 'benchmark20y' / (s + '.json') for s in sorted(splits['dev'])},
    'Watchlist': {s: CACHE / (s + '_2026-12-14.json') for g in watch for s in g['tickers']},
}
if any(set(splits['holdout']).intersection(group) for group in sources.values()):
    raise ValueError('Unexpected holdout overlap')
assets = {'/': HERE / 'index.html', '/lab.js': HERE / 'lab.js', '/style.css': HERE / 'style.css',
          '/charts.js': ROOT / 'frontend/node_modules/lightweight-charts/dist/lightweight-charts.standalone.production.js'}


@lru_cache(maxsize=220)
def bars(path):
    rows = json.loads(path.read_bytes())
    series = [[r['date'][:10], r['adjOpen'], r['adjHigh'], r['adjLow'], r['adjClose'], r['adjVolume']] for r in rows]
    return gzip.compress(json.dumps(series, separators=(',', ':'), allow_nan=False).encode(), compresslevel=2)


def revision():
    return '-'.join(str(p.stat().st_mtime_ns) for p in assets.values())


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        mime = 'application/json'
        compressed = False
        try:
            if path in assets:
                mime = {'.html':'text/html', '.css':'text/css', '.js':'application/javascript'}[assets[path].suffix]
                data = assets[path].read_bytes()
            elif path == '/catalog':
                data = json.dumps({k:list(v) for k,v in sources.items()}).encode()
            elif path == '/version':
                data = json.dumps(revision()).encode()
            elif path.startswith('/series/'):
                _, _, group, ticker = path.split('/')
                data = bars(sources[group][ticker])
                compressed = 'gzip' in self.headers.get('Accept-Encoding', '')
                if not compressed:
                    data = gzip.decompress(data)
            else:
                return self.send_error(404)
        except (KeyError, ValueError, FileNotFoundError):
            return self.send_error(404)
        self.send_response(200)
        if compressed:
            self.send_header('Content-Encoding','gzip')
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','private, max-age=3600' if path.startswith('/series/') else 'no-store')
        self.end_headers()
        self.wfile.write(data)


if __name__ == '__main__':
    ThreadingHTTPServer(('0.0.0.0', 3000), Handler).serve_forever()
