import test from 'node:test';
import assert from 'node:assert/strict';
import {
  levels,
  project,
  rewardRatio,
  snapPrice,
  translate,
  validDrawing,
} from '../src/chart/drawings.ts';
import { defaults, isStudy, tint } from '../src/chart/indicators.ts';
const bars = ['2026-04-01', '2026-04-02', '2026-04-06'].map((time) => ({
  time,
  open: 97,
  close: 104,
  high: 110,
  low: 92,
}));
const points = bars.slice(0, 2).map((b) => ({ date: b.time, price: b.close }));
test('drawing anchors round-trip across gaps, pan and zoom, and respect OHLC snap', () => {
  for (const dx of [1.2, 10, 31]) {
    const map = project({ x0: -15, dx, pixelAt: (p) => 200 - p, priceAt: (y) => 200 - y }, bars);
    for (const p of points) assert.deepEqual(map.anchor(map.screen(p)), p);
    assert.equal(map.anchor({ x: -15 + dx * 2, y: 91 }, true).price, 110);
  }
  assert.equal(snapPrice(bars[0], 96.9), 97);
  assert.equal(validDrawing({ points, color: '#abcdef', tool: 'trend', id: '1' }), true);
  assert.equal(validDrawing({ points, color: '#abcdef', tool: 'extension', id: '1' }), false);
});
test('moves clamp to the available sessions, linear vs log', () => {
  const shifted = translate(points, bars, 10, 7, false);
  assert.deepEqual(
    shifted.map((p) => p.date),
    bars.slice(1).map((b) => b.time),
  );
  assert.equal(shifted[0].price, 111);
  assert.equal(translate(points, bars, -5, 2, true)[0].price, 208);
});
test('Fibonacci projections and mirrored risk/reward', () => {
  assert.equal(levels(10, 30).find((p) => p.ratio === 0.5).price, 20);
  assert.equal(levels(30, 10, 50).find((p) => p.ratio === 1).price, 30);
  assert.equal(rewardRatio('long', 110, 105, 120), 2);
  assert.equal(rewardRatio('short', 110, 115, 100), 2);
  assert.equal(rewardRatio('short', 110, 110, 100), null);
  assert.equal(rewardRatio('long', 110, 115, 120), null);
});
test('indicator line preferences preserve legacy widths and compose transparency', () => {
  const s = defaults('EMA');
  for (const width of [0.5, 1, 1.5, 2, 3, 4])
    assert.ok(isStudy({ ...s, width, opacity: 65, style: 'dotted' }));
  assert.ok(!isStudy({ ...s, style: 'broken' }));
  assert.ok(!isStudy({ ...s, opacity: -1 }));
  assert.equal(tint('#aabbcc80', 50), '#aabbcc40');
  assert.equal(tint('#aabbcc', 0), '#aabbcc00');
});
