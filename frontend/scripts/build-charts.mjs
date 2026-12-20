// Derive cacheable chart files from the current release during the Pages build.
// The original /data files stay available for old clients and recovery.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import { Script } from 'node:vm';
import { deepStrictEqual } from 'node:assert';

const read = (name) => JSON.parse(readFileSync('dist/data/' + name + '.json', 'utf8'));
const index = read('index');
if (!index.snapshot) process.exit(0);
const id = index.snapshot.id;
if (!/^[a-f0-9]{32}$/.test(id)) throw Error('Invalid snapshot ID');
const path = 'dist/charts/' + id;
mkdirSync(path, { recursive: true });
// One independently decodable block per ticker. Render the UI before the rest
// of the response arrives. A trailing event marks each complete block.
const offline = process.env.PULSEWAVE_OFFLINE_HTML;
const blocks = [];
const fullBlocks = [];
function block(symbol, data) {
  const packed = gzipSync(JSON.stringify(data), { level: 6 }).toString('base64');
  return (
    `<script type="application/octet-stream" id="bars-${symbol}">${packed}</script>` +
    `<script>document.currentScript.previousElementSibling.dataset.ready='1';document.dispatchEvent(new Event('bars-${symbol}'))</script>`
  );
}
for (const symbol of [...index.watchlist].sort()) {
  if (!/^[A-Z0-9.-]+$/.test(symbol)) throw Error('Invalid symbol');
  const { timeframes, ...header } = read(symbol);
  deepStrictEqual(header.snapshot, index.snapshot);
  if (offline) fullBlocks.push(block(symbol, { ...header, timeframes }));
  for (const [tf, frame] of Object.entries(timeframes)) {
    const prefix = path + '/' + symbol + '-' + tf;
    const wave = frame.packages.pkg1_elliott_wave;
    const variants = wave.variants;
    delete wave.variants;
    for (const [key, variant] of Object.entries(variants)) {
      if (key === 'medium_strict') {
        for (const [field, value] of Object.entries(variant)) deepStrictEqual(wave[field], value);
      } else {
        writeFileSync(prefix + '-' + key + '.json', JSON.stringify({ id, symbol, tf, key, variant }));
      }
    }
    writeFileSync(prefix + '.json', JSON.stringify({ ...header, tf, frame }));
  }
  blocks.push(block(symbol, { ...header, timeframes }));
}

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
const data = JSON.stringify(index).replaceAll('<', '\\u003c');
const start =
  `<script type="application/json" id="market-index">${data}</script>` + `<script>${script}</script>`;
const page = (chunks) => head.split('</body>')[0] + start + chunks.join('') + '</body></html>';
writeFileSync('dist/index.html', page(blocks));
if (offline) writeFileSync(offline, page(fullBlocks));
