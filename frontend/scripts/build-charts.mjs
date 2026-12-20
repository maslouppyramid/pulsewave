// Derive cacheable chart files from the current release during the Pages build.
// The original /data files stay available for old clients and recovery.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { deepStrictEqual } from 'node:assert';

const read = name => JSON.parse(readFileSync('dist/data/' + name + '.json', 'utf8'));
const index = read('index');
if (!index.snapshot) process.exit(0);
const id = index.snapshot.id;
if (!/^[a-f0-9]{32}$/.test(id)) throw Error('Invalid snapshot ID');
const path = 'dist/charts/' + id;
mkdirSync(path, { recursive: true });
for (const symbol of index.watchlist) {
  const { timeframes, ...header } = read(symbol);
  deepStrictEqual(header.snapshot, index.snapshot);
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
}
// Start the selected chart request without a round trip for the watchlist.
const html = readFileSync('dist/index.html', 'utf8');
const data = JSON.stringify(index).replaceAll('<', '\\u003c');
writeFileSync('dist/index.html', html.replace('</body>', () =>
  '<script type="application/json" id="market-index">' + data + '</script></body>'));
