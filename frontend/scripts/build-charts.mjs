// Keep the dashboard small. Each direct chart URL also works if the browser
// can only load the document and subsequent data requests are blocked.
import { readFileSync, writeFileSync } from 'node:fs';
import { Script } from 'node:vm';
import { deepStrictEqual } from 'node:assert';

import { execFileSync } from 'node:child_process';

// Rebuild on each Pages deploy, including after the daily data sync.
execFileSync(process.env.PYTHON || 'python3', ['-m', 'backend.build_wave_map'], {cwd:'..', stdio:'inherit'});

const read = (name) => JSON.parse(readFileSync('dist/data/' + name + '.json', 'utf8'));
const index = read('index');
const source = readFileSync('dist/index.html', 'utf8');
const shell = source.split('<script type="application/json" id="market-index">')[0];
const js = shell.match(/<script type="module" crossorigin src="\.\/(assets\/[^"]+\.js)"><\/script>/);
const css = shell.match(/<link rel="stylesheet" crossorigin href="\.\/(assets\/[^"]+\.css)">/);
if (!js || !css) throw Error('Cannot inline app assets');
const code = readFileSync('dist/' + js[1], 'utf8');
const styles = readFileSync('dist/' + css[1], 'utf8');
const script = `(function(){"use strict";
${code}
})();`;
new Script(script); // Fail the build if Vite starts emitting module imports.
if (/<\/script/i.test(script) || /<\/style/i.test(styles)) throw Error('Unexpected asset markup');
const head = shell.replace(js[0], '').replace(css[0], () => '<style>' + styles + '</style>');
function jsonBlock(name, data) {
  const json = JSON.stringify(data).replaceAll('<', '\\u003c');
  return `<script type="application/json" id="market-${name}">${json}</script>`;
}
const start = head.split('</body>')[0] + jsonBlock('index', index);
const end = `<script>${script}</script></body></html>`;
writeFileSync('dist/index.html', start + end);

const offline = process.env.PULSEWAVE_OFFLINE_HTML;
const blocks = [];
for (const symbol of index.watchlist) {
  if (!/^[A-Z0-9.-]+$/.test(symbol)) throw Error('Invalid symbol');
  const payload = read(symbol);
  deepStrictEqual(payload.ticker, symbol);
  deepStrictEqual(payload.snapshot, index.snapshot);
  const block = jsonBlock(symbol, payload);
  const page = start.replace('<body ', `<body data-ticker="${symbol}" `) + block + end;
  writeFileSync('dist/' + symbol + '.html', page);
  if (offline) blocks.push(block);
}
if (offline) writeFileSync(offline, start + blocks.join('') + end);
