// Keep the dashboard small. Each direct chart URL also works if the browser
// can only load the document and subsequent data requests are blocked.
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve, sep } from 'node:path';
import { Script } from 'node:vm';
import { deepStrictEqual } from 'node:assert';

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
// Optional private data must never be added to dist or any deployable page.
if (offline && process.env.PULSEWAVE_PRIVATE_HISTORY) {
  if (resolve(offline).startsWith(resolve('..') + sep))
    throw Error('Private offline build must be outside the repository');
  const archive = JSON.parse(readFileSync(process.env.PULSEWAVE_PRIVATE_HISTORY, 'utf8'));
  const quotes = [];
  for (const [ticker, rows] of Object.entries(archive)) {
    if (!/^[A-Z0-9.-]+$/.test(ticker) || index.watchlist.includes(ticker))
      throw Error('Unexpected archived symbol');
    const [last_bar_date, , , , price] = rows.at(-1);
    quotes.push({
      ticker,
      price,
      last_bar_date,
      change_pct: (price / rows.at(-2)[4] - 1) * 100,
      data_source: 'Archive',
    });
    blocks.push(jsonBlock('archive-' + ticker, rows));
  }
  blocks.push(jsonBlock('archive-index', quotes));
}
if (offline) writeFileSync(offline, start + blocks.join('') + end);
